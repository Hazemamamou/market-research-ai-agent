import re
from typing import Literal, TypedDict
from urllib.parse import urlsplit

from langfuse import observe
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy
from pydantic import BaseModel, Field

from market_research.evidence_models import (
    EvidenceRequest,
    EvidenceResponse,
)
from market_research.models import ResearchPlan, ResearchRequest
from market_research.planner import ResearchPlanner, validate_plan
from market_research.rag import (
    EvidenceVectorStore,
    RetrievedChunk,
)
from market_research.research_service import ResearchService
from market_research.search_provider import (
    SearchProvider,
    SearchRateLimitError,
    SearchTimeoutError,
    SearchUnavailableError,
)


class WorkflowRequest(ResearchRequest):
    """User input for the complete research workflow."""

    max_sources: int = Field(default=5, ge=1, le=10)


class ResearchAnalysis(BaseModel):
    """Deterministic analysis of collected evidence."""

    source_count: int
    extracted_count: int
    snippet_only_count: int
    distinct_domains: int
    source_ids: list[str]


class WorkflowResponse(BaseModel):
    """Public output returned by the workflow API."""

    status: Literal["evidence_collected", "no_evidence"]
    research_job_id: str
    research_plan: ResearchPlan
    evidence: EvidenceResponse
    indexed_chunks: int = 0
    retrieved_chunks: list[RetrievedChunk] = Field(default_factory=list)
    analysis: ResearchAnalysis | None = None
    report_markdown: str


class ResearchState(TypedDict, total=False):
    request: WorkflowRequest
    # Server-assigned; scopes Qdrant indexing and retrieval to this run.
    research_job_id: str
    plan: ResearchPlan
    evidence: EvidenceResponse
    indexed_chunks: int
    retrieved_chunks: list[RetrievedChunk]
    analysis: ResearchAnalysis
    report_markdown: str


def escape_markdown(value: str) -> str:
    """Prevent source text from creating Markdown formatting."""
    normalized = " ".join(value.split())
    return re.sub(
        r"([\\`*_{}\[\]()#+.!|>~-])",
        r"\\\1",
        normalized,
    )


def build_research_graph(
    planner: ResearchPlanner,
    search_provider: SearchProvider,
    vector_store: EvidenceVectorStore | None = None,
):
    @observe(
        name="planning-agent",
        capture_input=False,
        capture_output=False,
    )
    async def planning_node(state: ResearchState) -> dict:
        plan = await planner.create_plan(state["request"])
        validate_plan(plan)
        return {"plan": plan}

    @observe(
        name="research-agent",
        capture_input=False,
        capture_output=False,
    )
    async def research_node(state: ResearchState) -> dict:
        request = state["request"]
        plan = state["plan"]
        # Use the first planned question to focus the search.
        objective = f"{request.objective}. {plan.research_questions[0]}"
        evidence_request = EvidenceRequest(
            industry=request.industry,
            region=request.region,
            objective=objective,
            max_sources=request.max_sources,
        )
        service = ResearchService(search_provider)
        evidence = await service.collect(evidence_request)
        return {"evidence": evidence}

    @observe(
        name="index-evidence",
        capture_input=False,
        capture_output=False,
    )
    async def index_evidence_node(state: ResearchState) -> dict:
        if vector_store is None:
            return {"indexed_chunks": 0}

        count = await vector_store.index(
            state["evidence"].sources,
            research_job_id=state["research_job_id"],
        )

        return {"indexed_chunks": count}

    @observe(
        name="retrieve-context",
        capture_input=False,
        capture_output=False,
    )
    async def retrieve_context_node(state: ResearchState) -> dict:
        if vector_store is None:
            return {"retrieved_chunks": []}

        chunks = await vector_store.search(
            state["plan"].research_questions[0],
            limit=5,
            research_job_id=state["research_job_id"],
        )

        # Restrict context to URLs found in this execution.
        current_urls = {str(source.url) for source in state["evidence"].sources}

        return {
            "retrieved_chunks": [chunk for chunk in chunks if chunk.url in current_urls]
        }

    @observe(
        name="analysis-agent",
        capture_input=False,
        capture_output=False,
    )
    def analysis_node(state: ResearchState) -> dict:
        sources = state["evidence"].sources

        domains = {urlsplit(str(source.url)).hostname for source in sources}

        analysis = ResearchAnalysis(
            source_count=len(sources),
            extracted_count=sum(
                source.evidence_type == "page_extract" for source in sources
            ),
            snippet_only_count=sum(
                source.evidence_type == "search_snippet" for source in sources
            ),
            distinct_domains=len(domains),
            source_ids=[source.source_id for source in sources],
        )

        return {"analysis": analysis}

    @observe(
        name="report-agent",
        capture_input=False,
        capture_output=False,
    )
    def report_node(state: ResearchState) -> dict:
        request = state["request"]
        plan = state["plan"]
        evidence = state["evidence"]
        analysis = state.get("analysis")

        lines = [
            "# Market Research — Evidence Review",
            "",
            f"**Industry:** {escape_markdown(request.industry)}",
            f"**Region:** {escape_markdown(request.region)}",
            "",
            "## Research questions",
        ]

        for question in plan.research_questions:
            lines.append(f"- {escape_markdown(question)}")

        lines.extend(["", "## Evidence assessment"])

        if analysis is None:
            lines.append(
                "No usable sources were collected. No factual conclusions can be drawn."
            )
        else:
            lines.extend(
                [
                    f"- Sources collected: {analysis.source_count}",
                    f"- Page extracts: {analysis.extracted_count}",
                    f"- Snippet-only sources: {analysis.snippet_only_count}",
                    f"- Distinct domains: {analysis.distinct_domains}",
                ]
            )

        lines.extend(["", "## Sources"])

        if not evidence.sources:
            lines.append("No sources available.")

        for source in evidence.sources:
            title = escape_markdown(source.title)
            excerpt = escape_markdown(source.excerpt[:250])

            lines.extend(
                [
                    f"- **[{source.source_id}]({source.url})** {title}",
                    f"  - Type: {source.evidence_type}",
                    f"  - Unverified excerpt: {excerpt}",
                ]
            )

        lines.extend(["", "## Limitations"])

        for limitation in plan.limitations:
            lines.append(f"- {escape_markdown(limitation)}")

        for warning in evidence.warnings:
            lines.append(f"- {escape_markdown(warning)}")

        lines.append(
            "- The sources have not been independently "
            "fact-checked. No strategic recommendations "
            "are generated at this stage."
        )

        retrieved = state.get("retrieved_chunks", [])

        lines.extend(
            [
                "",
                "## Semantically retrieved evidence",
            ]
        )

        if not retrieved:
            lines.append("No matching indexed passages were retrieved.")

        for chunk in retrieved:
            lines.append(
                f"- [{chunk.source_id}]({chunk.url}) "
                f"{escape_markdown(chunk.text[:250])}"
            )
        return {"report_markdown": "\n".join(lines)}
        # Choose the next step based on available evidence.

    def route_after_research(
        state: ResearchState,
    ) -> Literal["analyze", "report"]:
        if state["evidence"].sources:
            return "analyze"

        return "report"

    # Build the graph.
    workflow = StateGraph(ResearchState)

    workflow.add_node("plan", planning_node)
    workflow.add_node(
        "research",
        research_node,
        retry_policy=RetryPolicy(
            max_attempts=2,
            retry_on=(
                SearchRateLimitError,
                SearchTimeoutError,
                SearchUnavailableError,
            ),
        ),
    )
    workflow.add_node("index_evidence", index_evidence_node)
    workflow.add_node("retrieve_context", retrieve_context_node)
    workflow.add_node("analyze", analysis_node)
    workflow.add_node("report", report_node)

    # Fixed transitions.
    workflow.add_edge(START, "plan")
    workflow.add_edge("plan", "research")
    workflow.add_edge("research", "index_evidence")
    workflow.add_edge("index_evidence", "retrieve_context")

    # Conditional transition.
    workflow.add_conditional_edges(
        "retrieve_context",
        route_after_research,
        {
            "analyze": "analyze",
            "report": "report",
        },
    )
    workflow.add_edge("analyze", "report")
    workflow.add_edge("report", END)

    return workflow.compile()
