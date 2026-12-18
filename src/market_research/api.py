import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from time import perf_counter
from typing import Annotated
from uuid import uuid4

import httpx
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from langfuse import get_client
from openai import AsyncOpenAI
from pydantic import BaseModel, Field
from qdrant_client.http.exceptions import ApiException as QdrantApiException

from market_research.analysis import compare_competitors
from market_research.evidence_models import (
    EvidenceRequest,
    EvidenceResponse,
)
from market_research.models import (
    ComparisonResult,
    Competitor,
    ResearchPlan,
    ResearchRequest,
)
from market_research.observability import measure_async, traced_research_run
from market_research.orchestration import (
    WorkflowRequest,
    WorkflowResponse,
    build_research_graph,
)
from market_research.planner import (
    AzureResearchPlanner,
    PlannerInvalidOutputError,
    PlannerTimeoutError,
    PlannerUnavailableError,
    ResearchPlanner,
)
from market_research.rag import (
    EmbeddingTimeoutError,
    EmbeddingUnavailableError,
    EvidenceVectorStore,
    RagConfigurationError,
    RetrievedChunk,
)
from market_research.rag_dependencies import get_vector_store
from market_research.research_service import ResearchService
from market_research.sample_data import load_sample_competitors
from market_research.search_provider import (
    SearchInvalidResponseError,
    SearchProvider,
    SearchRateLimitError,
    SearchTimeoutError,
    SearchUnavailableError,
    TavilySearchProvider,
)

# Local runs read .env; real environment variables (Docker, CI) take priority.
load_dotenv(override=False)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    # Export queued telemetry once at shutdown, not on every request.
    get_client().flush()


# 1. CREATE FASTAPI APP
app = FastAPI(
    lifespan=lifespan,
    title="Market Research AI Agent",
    version="0.3.0",
    description="AI-powered market research backend",
)


@app.exception_handler(RagConfigurationError)
async def handle_rag_configuration_error(
    _: Request,
    __: RagConfigurationError,
) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={
            "detail": (
                "Research indexing is misconfigured. Verify the Azure OpenAI "
                "embedding deployment and Qdrant collection dimensions."
            ),
            "code": "rag_configuration_error",
        },
    )


@app.exception_handler(EmbeddingTimeoutError)
async def handle_embedding_timeout(
    _: Request,
    __: EmbeddingTimeoutError,
) -> JSONResponse:
    return JSONResponse(
        status_code=504,
        content={
            "detail": "Embedding generation timed out. Please try again.",
            "code": "embedding_timeout",
        },
    )


@app.exception_handler(EmbeddingUnavailableError)
async def handle_embedding_unavailable(
    _: Request,
    __: EmbeddingUnavailableError,
) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={
            "detail": "The embedding provider is unavailable. Please try again.",
            "code": "embedding_unavailable",
        },
    )


@app.exception_handler(QdrantApiException)
async def handle_qdrant_unavailable(
    _: Request,
    __: QdrantApiException,
) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={
            "detail": "The research vector store is unavailable. Please try again.",
            "code": "vector_store_unavailable",
        },
    )


# ROOT ENDPOINT
@app.get("/", tags=["System"])
def root() -> dict[str, str]:
    return {
        "name": "Market Research AI Agent",
        "version": "0.3.0",
        "status": "running",
        "documentation": "/docs",
        "health": "/health",
    }


# 2. DEPENDENCY INJECTION
def get_competitors() -> list[Competitor]:
    """Provide a fresh fictional competitor dataset."""
    return load_sample_competitors()


CompetitorsDep = Annotated[
    list[Competitor],
    Depends(get_competitors),
]


# 3. MIDDLEWARE
@app.middleware("http")
async def add_request_metadata(request: Request, call_next):
    start = perf_counter()

    response = await call_next(request)

    response.headers["X-Request-ID"] = str(uuid4())
    response.headers["X-Process-Time"] = f"{perf_counter() - start:.4f}"

    return response


# 4. HEALTH ENDPOINT
@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "healthy"}


# 5. LIST COMPETITORS
@app.get(
    "/api/v1/competitors",
    response_model=list[Competitor],
)
def list_competitors(
    competitors: CompetitorsDep,
) -> list[Competitor]:
    return competitors


# 6. GET ONE COMPETITOR
@app.get(
    "/api/v1/competitors/{name}",
    response_model=Competitor,
)
def get_competitor(
    name: str,
    competitors: CompetitorsDep,
) -> Competitor:

    match = next(
        (item for item in competitors if item.name.casefold() == name.casefold()),
        None,
    )

    if match is None:
        raise HTTPException(
            status_code=404,
            detail="Competitor not found",
        )

    return match


# 7. COMPARE COMPETITORS
@app.post(
    "/api/v1/research/compare",
    response_model=ComparisonResult,
)
def compare_research(
    request: ResearchRequest,
    competitors: CompetitorsDep,
) -> ComparisonResult:

    return compare_competitors(
        request,
        competitors,
    )


async def get_planner() -> AsyncIterator[ResearchPlanner]:
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    api_key = os.getenv("AZURE_OPENAI_API_KEY")
    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT")

    if not endpoint or not api_key or not deployment:
        raise HTTPException(
            status_code=503,
            detail="Research planner is not configured",
        )

    if not endpoint.startswith("https://"):
        raise HTTPException(
            status_code=503,
            detail="Invalid Azure OpenAI endpoint",
        )

    # Create and clean up the client safely.
    async with AsyncOpenAI(
        base_url=f"{endpoint.rstrip('/')}/openai/v1/",
        api_key=api_key,
        timeout=10.0,
        max_retries=1,
    ) as client:
        yield AzureResearchPlanner(client, deployment)


@app.post(
    "/api/v1/research/plan",
    response_model=ResearchPlan,
)
async def plan_research(
    request: ResearchRequest,
    planner: Annotated[ResearchPlanner, Depends(get_planner)],
) -> ResearchPlan:
    try:
        return await planner.create_plan(request)

    except PlannerTimeoutError as exc:
        raise HTTPException(
            status_code=504,
            detail="Research planning timed out",
        ) from exc

    except PlannerUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail="LLM provider unavailable",
        ) from exc

    except PlannerInvalidOutputError as exc:
        raise HTTPException(
            status_code=502,
            detail="LLM returned an unusable research plan",
        ) from exc


async def get_search_provider() -> AsyncIterator[SearchProvider]:
    key = os.getenv("TAVILY_API_KEY")

    if not key:
        raise HTTPException(
            status_code=503,
            detail="Search is not configured",
        )

    async with httpx.AsyncClient(
        timeout=10.0,
        follow_redirects=False,
    ) as client:
        yield TavilySearchProvider(client, key)


@app.post(
    "/api/v1/research/evidence",
    response_model=EvidenceResponse,
)
async def collect_evidence(
    request: EvidenceRequest,
    provider: Annotated[
        SearchProvider,
        Depends(get_search_provider),
    ],
) -> EvidenceResponse:
    try:
        service = ResearchService(provider)
        return await service.collect(request)

    except SearchTimeoutError as exc:
        raise HTTPException(
            status_code=504,
            detail="Search timed out",
        ) from exc

    except (
        SearchRateLimitError,
        SearchUnavailableError,
    ) as exc:
        raise HTTPException(
            status_code=503,
            detail="Search provider unavailable",
        ) from exc

    except SearchInvalidResponseError as exc:
        raise HTTPException(
            status_code=502,
            detail="Invalid search provider response",
        ) from exc


@app.post(
    "/api/v1/research/run",
    response_model=WorkflowResponse,
)
async def run_research_workflow(
    request: WorkflowRequest,
    planner: Annotated[
        ResearchPlanner,
        Depends(get_planner),
    ],
    provider: Annotated[
        SearchProvider,
        Depends(get_search_provider),
    ],
    store: Annotated[
        EvidenceVectorStore,
        Depends(get_vector_store),
    ],
) -> WorkflowResponse:
    graph = build_research_graph(
        planner=planner,
        search_provider=provider,
        vector_store=store,
    )

    # Server-assigned, never taken from the client: scopes Qdrant
    # indexing and retrieval to this run only.
    research_job_id = str(uuid4())

    try:
        result = await measure_async(
            "research_workflow",
            traced_research_run,
            graph,
            request,
            research_job_id,
        )

    except PlannerTimeoutError as exc:
        raise HTTPException(
            status_code=504,
            detail="Research planning timed out",
        ) from exc

    except SearchTimeoutError as exc:
        raise HTTPException(
            status_code=504,
            detail="Evidence collection timed out",
        ) from exc

    except (
        PlannerUnavailableError,
        SearchUnavailableError,
        SearchRateLimitError,
    ) as exc:
        raise HTTPException(
            status_code=503,
            detail="Research provider unavailable",
        ) from exc

    except (
        PlannerInvalidOutputError,
        SearchInvalidResponseError,
    ) as exc:
        raise HTTPException(
            status_code=502,
            detail="Research provider returned invalid output",
        ) from exc

    evidence = result["evidence"]

    return WorkflowResponse(
        status=("evidence_collected" if evidence.sources else "no_evidence"),
        research_job_id=research_job_id,
        research_plan=ResearchPlan.model_validate(result["plan"].model_dump()),
        evidence=evidence,
        indexed_chunks=result.get("indexed_chunks", 0),
        retrieved_chunks=result.get("retrieved_chunks", []),
        analysis=result.get("analysis"),
        report_markdown=result["report_markdown"],
    )


class SemanticSearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=500)
    limit: int = Field(default=5, ge=1, le=10)
    research_job_id: str = Field(min_length=1, max_length=100)


@app.post(
    "/api/v1/research/search",
    response_model=list[RetrievedChunk],
)
async def search_research_knowledge(
    request: SemanticSearchRequest,
    store: Annotated[
        EvidenceVectorStore,
        Depends(get_vector_store),
    ],
):
    try:
        return await store.search(
            request.query,
            limit=request.limit,
            research_job_id=request.research_job_id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc
