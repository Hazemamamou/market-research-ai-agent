import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.market_research.models import ResearchPlan, ResearchRequest
from src.market_research.planner import (
    AzureResearchPlanner,
    PlannerInvalidOutputError,
    validate_plan,
)


def sample_plan() -> ResearchPlan:
    return ResearchPlan(
        research_questions=[
            "Who are the competitors?",
            "What products do they offer?",
            "What are the market trends?",
        ],
        source_types=["Official websites"],
        analysis_steps=["Collect and compare evidence"],
        limitations=["Pricing may be unavailable"],
    )


def sample_request() -> ResearchRequest:
    return ResearchRequest(
        industry="Customer Service AI",
        region="Canada",
        objective="Compare AI customer service providers",
    )


def test_valid_plan() -> None:
    validate_plan(sample_plan())


def test_invalid_plan() -> None:
    plan = sample_plan()
    plan.research_questions = ["Only one question"]

    with pytest.raises(PlannerInvalidOutputError):
        validate_plan(plan)


def test_azure_planner_with_mock() -> None:
    """Test the SDK integration logic without real Azure calls."""

    # Simulate a parsed response from the OpenAI SDK.
    fake_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    refusal=None,
                    parsed=sample_plan(),
                )
            )
        ]
    )

    fake_client = MagicMock()
    fake_client.chat.completions.parse = AsyncMock(return_value=fake_response)

    planner = AzureResearchPlanner(
        client=fake_client,
        deployment="test-deployment",
    )

    result = asyncio.run(planner.create_plan(sample_request()))

    assert len(result.research_questions) == 3

    fake_client.chat.completions.parse.assert_awaited_once()
