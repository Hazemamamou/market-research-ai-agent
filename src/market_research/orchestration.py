import re
from typing import Literal, TypedDict
from urllib.parse import urlsplit

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from market_research.evidence_models import (
    EvidenceRequest,
    EvidenceResponse,
)
from market_research.models import ResearchPlan, ResearchRequest
from market_research.planner import ResearchPlanner, validate_plan
from market_research.research_service import ResearchService
from market_research.search_provider import SearchProvider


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
    research_plan: ResearchPlan
    evidence: EvidenceResponse
    analysis: ResearchAnalysis | None = None
    report_markdown: str


class ResearchState(TypedDict, total=False):
    request: WorkflowRequest
    plan: ResearchPlan
    evidence: EvidenceResponse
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
):
    async def planning_node(state: ResearchState) -> dict:
        plan = await planner.create_plan(state["request"])
        validate_plan(plan)
        return {"plan": plan}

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
    workflow.add_node("research", research_node)
    workflow.add_node("analyze", analysis_node)
    workflow.add_node("report", report_node)

    # Fixed transitions.
    workflow.add_edge(START, "plan")
    workflow.add_edge("plan", "research")

    # Conditional transition.
    workflow.add_conditional_edges(
        "research",
        route_after_research,
        {
            "analyze": "analyze",
            "report": "report",
        },
    )

    workflow.add_edge("analyze", "report")
    workflow.add_edge("report", END)

    return workflow.compile()
