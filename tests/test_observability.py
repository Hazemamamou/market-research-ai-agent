import asyncio
import logging

import pytest

from market_research.observability import (
    estimate_llm_cost,
    measure_async,
    traced_research_run,
)


def test_estimate_llm_cost():
    cost = estimate_llm_cost(
        input_tokens=2000,
        output_tokens=500,
        input_price_per_million=2.0,
        output_price_per_million=8.0,
    )

    assert cost == pytest.approx(0.008)


def test_estimate_llm_cost_rejects_negative_values():
    with pytest.raises(ValueError):
        estimate_llm_cost(-1, 0, 1.0, 1.0)


def test_measure_async_returns_result_and_logs(caplog):
    async def operation(value):
        return value * 2

    with caplog.at_level(logging.INFO, logger="market_research.observability"):
        result = asyncio.run(measure_async("double", operation, 21))

    assert result == 42
    assert "operation=double duration_ms=" in caplog.text


def test_measure_async_logs_on_failure(caplog):
    async def failing():
        raise RuntimeError("boom")

    with caplog.at_level(logging.INFO, logger="market_research.observability"):
        with pytest.raises(RuntimeError):
            asyncio.run(measure_async("failing", failing))

    assert "operation=failing" in caplog.text


class FakeGraph:
    def __init__(self):
        self.inputs = []

    async def ainvoke(self, state):
        self.inputs.append(state)
        return {"report_markdown": "ok"}


def test_traced_run_invokes_graph_once_with_job_id():
    graph = FakeGraph()

    result = asyncio.run(
        measure_async(
            "research_workflow",
            traced_research_run,
            graph,
            "request",
            "job-1",
        )
    )

    assert result == {"report_markdown": "ok"}
    assert graph.inputs == [{"request": "request", "research_job_id": "job-1"}]
