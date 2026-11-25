from src.market_research.analysis import (
    compare_competitors,
    find_common_features,
)
from src.market_research.models import ResearchRequest
from src.market_research.sample_data import load_sample_competitors


def make_request(limit: int = 5) -> ResearchRequest:
    return ResearchRequest(
        industry="Customer Service AI",
        region="Canada",
        objective="Compare customer support vendors",
        max_competitors=limit,
    )


def test_filters_by_region() -> None:
    result = compare_competitors(
        make_request(),
        load_sample_competitors(),
    )

    assert result.total_competitors == 3
    assert all(c.region == "Canada" for c in result.competitors)


def test_respects_competitor_limit() -> None:
    result = compare_competitors(
        make_request(limit=2),
        load_sample_competitors(),
    )

    assert result.total_competitors == 2


def test_common_features() -> None:
    features = find_common_features(load_sample_competitors()[:3])

    assert "knowledge search" in features
    assert "chatbot" in features


def test_no_matching_competitors() -> None:
    request = ResearchRequest(
        industry="Healthcare Technology",
        region="Canada",
        objective="Compare healthcare solutions",
    )

    result = compare_competitors(
        request,
        load_sample_competitors(),
    )

    assert result.total_competitors == 0
    assert result.common_features == []
