from time import perf_counter
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request

from market_research.analysis import compare_competitors
from market_research.models import (
    ComparisonResult,
    Competitor,
    ResearchRequest,
)
from market_research.sample_data import load_sample_competitors

# 1. CREATE FASTAPI APP
app = FastAPI(
    title="Market Research AI Agent",
    version="0.3.0",
)


# 2. DEPENDENCY INJECTION
def get_competitors() -> list[Competitor]:
    """Provide a fresh fictional competitor dataset."""
    return load_sample_competitors()


CompetitorsDep = Annotated[
    list[Competitor],
    Depends(get_competitors),
]


# 3. MIDDLEWARE
@app.middleware("http")
async def add_request_metadata(request: Request, call_next):
    start = perf_counter()

    response = await call_next(request)

    response.headers["X-Request-ID"] = str(uuid4())
    response.headers["X-Process-Time"] = f"{perf_counter() - start:.4f}"

    return response


# 4. HEALTH ENDPOINT
@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "healthy"}


# 5. LIST COMPETITORS
@app.get(
    "/api/v1/competitors",
    response_model=list[Competitor],
)
def list_competitors(
    competitors: CompetitorsDep,
) -> list[Competitor]:
    return competitors


# 6. GET ONE COMPETITOR
@app.get(
    "/api/v1/competitors/{name}",
    response_model=Competitor,
)
def get_competitor(
    name: str,
    competitors: CompetitorsDep,
) -> Competitor:

    match = next(
        (item for item in competitors if item.name.casefold() == name.casefold()),
        None,
    )

    if match is None:
        raise HTTPException(
            status_code=404,
            detail="Competitor not found",
        )

    return match


# 7. COMPARE COMPETITORS
@app.post(
    "/api/v1/research/compare",
    response_model=ComparisonResult,
)
def compare_research(
    request: ResearchRequest,
    competitors: CompetitorsDep,
) -> ComparisonResult:

    return compare_competitors(
        request,
        competitors,
    )
