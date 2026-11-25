import pytest

from src.market_research.main import build_welcome_message


def test_welcome_message() -> None:
    result = build_welcome_message("Research Agent")

    assert result == "Research Agent is ready."


def test_empty_app_name() -> None:
    with pytest.raises(ValueError):
        build_welcome_message("   ")
