from fastapi.testclient import TestClient

from market_research.rag import RagConfigurationError
from src.market_research.api import (
    app,
    get_competitors,
    get_planner,
    get_search_provider,
    get_vector_store,
)
from src.market_research.evidence_models import SearchHit
from src.market_research.models import ResearchPlan

client = TestClient(app)

VALID_REQUEST = {
    "industry": "Customer Service AI",
    "region": "Canada",
    "objective": "Compare customer support vendors",
    "max_competitors": 5,
}


def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_list_competitors():
    response = client.get("/api/v1/competitors")

    assert response.status_code == 200
    assert len(response.json()) == 4


def test_get_competitor():
    response = client.get("/api/v1/competitors/Maple%20Support%20AI")

    assert response.status_code == 200
    assert response.json()["name"] == "Maple Support AI"


def test_competitor_not_found():
    response = client.get("/api/v1/competitors/Unknown")

    assert response.status_code == 404
    assert response.json()["detail"] == "Competitor not found"


def test_compare_competitors():
    response = client.post(
        "/api/v1/research/compare",
        json=VALID_REQUEST,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_competitors"] == 3
    assert "knowledge search" in data["common_features"]


def test_invalid_request():
    invalid = {
        **VALID_REQUEST,
        "max_competitors": 100,
    }

    response = client.post(
        "/api/v1/research/compare",
        json=invalid,
    )

    assert response.status_code == 422


def test_empty_results():
    request = {
        **VALID_REQUEST,
        "industry": "Healthcare AI",
    }

    response = client.post(
        "/api/v1/research/compare",
        json=request,
    )

    assert response.status_code == 200
    assert response.json()["total_competitors"] == 0


def test_middleware_headers():
    response = client.get("/health")

    assert response.headers["X-Request-ID"]
    assert float(response.headers["X-Process-Time"]) >= 0


def test_dependency_override():
    # Replace the normal dataset with an empty one.
    app.dependency_overrides[get_competitors] = lambda: []

    try:
        response = client.post(
            "/api/v1/research/compare",
            json=VALID_REQUEST,
        )

        assert response.status_code == 200
        assert response.json()["total_competitors"] == 0

    finally:
        app.dependency_overrides.clear()


class FakeEvidenceProvider:
    async def search(self, query, max_results):
        return [
            SearchHit(
                title="Demo",
                url="https://example.org/research",
                snippet="Example market research",
            )
        ]


def test_evidence_endpoint():
    app.dependency_overrides[get_search_provider] = lambda: FakeEvidenceProvider()

    try:
        response = client.post(
            "/api/v1/research/evidence",
            json={
                "industry": "Customer Service AI",
                "region": "Canada",
                "objective": "Compare customer service companies",
                "max_sources": 5,
            },
        )

        assert response.status_code == 200

        data = response.json()

        assert data["sources"][0]["source_id"] == "S1"
        assert data["sources"][0]["evidence_type"] == ("search_snippet")
    finally:
        app.dependency_overrides.pop(
            get_search_provider,
            None,
        )


def test_invalid_evidence_request():
    app.dependency_overrides[get_search_provider] = lambda: FakeEvidenceProvider()

    try:
        response = client.post(
            "/api/v1/research/evidence",
            json={
                "industry": "AI",
                "region": "Canada",
                "objective": "Short",
            },
        )

        assert response.status_code == 422

    finally:
        app.dependency_overrides.pop(
            get_search_provider,
            None,
        )


class WorkflowTestPlanner:
    async def create_plan(self, request):
        return ResearchPlan(
            research_questions=[
                "Who competes in this market?",
                "What products are offered?",
                "What market trends exist?",
            ],
            source_types=["Official websites"],
            analysis_steps=["Review collected sources"],
            limitations=["Incomplete public information"],
        )


class WorkflowTestSearch:
    async def search(self, query, max_results):
        return [
            SearchHit(
                title="Test Source",
                url="https://example.org/source",
                snippet="Example source summary",
            )
        ]


class WorkflowTestVectorStore:
    def __init__(self):
        self.job_ids = []

    async def index(self, sources, *, research_job_id):
        self.job_ids.append(research_job_id)
        return len(sources)

    async def search(self, query, limit=5, *, research_job_id):
        self.job_ids.append(research_job_id)
        return []


class MisconfiguredVectorStore(WorkflowTestVectorStore):
    async def index(self, sources, *, research_job_id):
        raise RagConfigurationError("deployment not found")


def test_run_research_endpoint():
    store = WorkflowTestVectorStore()
    app.dependency_overrides[get_planner] = lambda: WorkflowTestPlanner()
    app.dependency_overrides[get_search_provider] = lambda: WorkflowTestSearch()
    app.dependency_overrides[get_vector_store] = lambda: store

    try:
        response = client.post(
            "/api/v1/research/run",
            json={
                "industry": "Customer Service AI",
                "region": "Canada",
                "objective": "Compare customer service providers",
                "max_competitors": 5,
                "max_sources": 5,
            },
        )

        assert response.status_code == 200

        data = response.json()

        assert data["status"] == "evidence_collected"
        assert data["analysis"]["source_count"] == 1
        assert data["evidence"]["sources"][0]["source_id"] == "S1"

        # One server-assigned job ID scopes both indexing and retrieval.
        assert data["research_job_id"]
        assert store.job_ids == [data["research_job_id"]] * 2

    finally:
        app.dependency_overrides.pop(get_planner, None)
        app.dependency_overrides.pop(get_search_provider, None)
        app.dependency_overrides.pop(get_vector_store, None)


def test_run_research_reports_rag_configuration_error():
    app.dependency_overrides[get_planner] = lambda: WorkflowTestPlanner()
    app.dependency_overrides[get_search_provider] = lambda: WorkflowTestSearch()
    app.dependency_overrides[get_vector_store] = lambda: MisconfiguredVectorStore()

    try:
        response = client.post(
            "/api/v1/research/run",
            json={
                "industry": "Customer Service AI",
                "region": "Canada",
                "objective": "Compare customer service providers",
                "max_competitors": 5,
                "max_sources": 5,
            },
        )

        assert response.status_code == 503
        assert response.json()["code"] == "rag_configuration_error"
        assert "deployment not found" not in response.text
    finally:
        app.dependency_overrides.pop(get_planner, None)
        app.dependency_overrides.pop(get_search_provider, None)
        app.dependency_overrides.pop(get_vector_store, None)
