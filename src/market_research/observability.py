import logging
from time import perf_counter

from langfuse import observe

logger = logging.getLogger(__name__)


@observe(
    name="market-research-workflow",
    as_type="agent",
    capture_input=False,
    capture_output=False,
)
async def traced_research_run(
    graph,
    request,
    research_job_id: str,
):
    return await graph.ainvoke(
        {
            "request": request,
            "research_job_id": research_job_id,
        }
    )


async def measure_async(
    operation_name: str,
    operation,
    *args,
    **kwargs,
):
    start = perf_counter()

    try:
        return await operation(*args, **kwargs)
    finally:
        duration_ms = (perf_counter() - start) * 1000

        logger.info(
            "operation=%s duration_ms=%.2f",
            operation_name,
            duration_ms,
        )


def estimate_llm_cost(
    input_tokens: int,
    output_tokens: int,
    input_price_per_million: float,
    output_price_per_million: float,
) -> float:
    if (
        min(
            input_tokens,
            output_tokens,
            input_price_per_million,
            output_price_per_million,
        )
        < 0
    ):
        raise ValueError("Costs and token counts cannot be negative")

    return (
        input_tokens * input_price_per_million
        + output_tokens * output_price_per_million
    ) / 1_000_000
