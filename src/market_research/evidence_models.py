from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class EvidenceRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    industry: str = Field(min_length=3)
    region: str = Field(min_length=2)
    objective: str = Field(min_length=10)
    max_sources: int = Field(default=5, ge=1, le=10)


class SearchHit(BaseModel):
    """Normalized result returned by a search provider."""

    title: str = Field(min_length=1)
    url: HttpUrl
    snippet: str = ""
    raw_content: str | None = None
    published_date: str | None = None


class EvidenceSource(BaseModel):
    """Evidence with source provenance."""

    source_id: str
    title: str
    url: HttpUrl
    snippet: str
    excerpt: str
    evidence_type: Literal["page_extract", "search_snippet"]
    retrieved_at: datetime
    published_date: str | None = None


class EvidenceResponse(BaseModel):
    query: str
    sources: list[EvidenceSource]
    warnings: list[str]
