import os
from collections.abc import AsyncIterator
from time import perf_counter
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request
from openai import AsyncOpenAI

from market_research.analysis import compare_competitors
from market_research.models import (
    ComparisonResult,
    Competitor,
    ResearchPlan,
    ResearchRequest,
)
from market_research.planner import (
    AzureResearchPlanner,
    PlannerInvalidOutputError,
    PlannerTimeoutError,
    PlannerUnavailableError,
    ResearchPlanner,
)
from market_research.sample_data import load_sample_competitors

# 1. CREATE FASTAPI APP
app = FastAPI(
    title="Market Research AI Agent",
    version="0.3.0",
)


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
