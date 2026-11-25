import pytest
from pydantic import ValidationError

from src.market_research.models import ResearchRequest


def test_valid_research_request() -> None:
    request = ResearchRequest(
        industry="Customer Service AI",
        region="Canada",
        objective="Compare customer support vendors",
    )

    assert request.max_competitors == 5


def test_invalid_competitor_limit() -> None:
    with pytest.raises(ValidationError):
        ResearchRequest(
            industry="Customer Service AI",
            region="Canada",
            objective="Compare customer support vendors",
            max_competitors=100,
        )


def test_empty_industry_is_rejected() -> None:
    with pytest.raises(ValidationError):
        ResearchRequest(
            industry="",
            region="Canada",
            objective="Compare customer support vendors",
        )
