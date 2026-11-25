from fastapi.testclient import TestClient

from src.market_research.api import app, get_competitors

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
