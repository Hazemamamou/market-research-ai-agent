import asyncio

from src.market_research.evidence_models import SearchHit
from src.market_research.models import ResearchPlan
from src.market_research.orchestration import (
    WorkflowRequest,
    build_research_graph,
)


class FakePlanner:
    def __init__(self):
        self.calls = 0

    async def create_plan(self, request):
        self.calls += 1

        return ResearchPlan(
            research_questions=[
                "Who are the competitors?",
                "What products do they offer?",
                "What market trends exist?",
            ],
            source_types=["Official websites"],
            analysis_steps=["Collect evidence"],
            limitations=["Some information is unavailable"],
        )


class FakeSearchProvider:
    def __init__(self, empty=False):
        self.empty = empty
        self.calls = 0

    async def search(self, query, max_results):
        self.calls += 1

        if self.empty:
            return []

        return [
            SearchHit(
                title="Example Market Report",
                url="https://example.org/market",
                snippet="Example research summary",
                raw_content="Example source content",
            ),
        ]


def make_request():
    return WorkflowRequest(
        industry="Customer Service AI",
        region="Canada",
        objective="Compare AI customer service providers",
        max_sources=5,
    )


def test_complete_workflow():
    planner = FakePlanner()
    provider = FakeSearchProvider()

    graph = build_research_graph(planner, provider)

    result = asyncio.run(graph.ainvoke({"request": make_request()}))

    assert planner.calls == 1
    assert provider.calls == 1

    assert len(result["plan"].research_questions) == 3
    assert len(result["evidence"].sources) == 1

    assert result["analysis"].source_count == 1
    assert result["analysis"].extracted_count == 1

    assert "S1" in result["report_markdown"]
    assert "https://example.org/market" in (result["report_markdown"])


def test_no_evidence_skips_analysis():
    planner = FakePlanner()
    provider = FakeSearchProvider(empty=True)

    graph = build_research_graph(planner, provider)

    result = asyncio.run(graph.ainvoke({"request": make_request()}))

    assert result["evidence"].sources == []
    assert "analysis" not in result

    assert "No usable sources" in (result["report_markdown"])


class RecordingVectorStore:
    def __init__(self):
        self.calls = []

    async def index(self, sources, *, research_job_id):
        self.calls.append(("index", research_job_id))
        return len(sources)

    async def search(self, query, limit=5, *, research_job_id):
        self.calls.append(("search", research_job_id))
        return []


def test_vector_store_calls_are_job_scoped():
    store = RecordingVectorStore()
    graph = build_research_graph(FakePlanner(), FakeSearchProvider(), store)

    asyncio.run(graph.ainvoke({"request": make_request(), "research_job_id": "job-42"}))

    assert store.calls == [("index", "job-42"), ("search", "job-42")]
