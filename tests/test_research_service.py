import asyncio

from src.market_research.evidence_models import (
    EvidenceRequest,
    SearchHit,
)
from src.market_research.research_service import ResearchService


class FakeSearchProvider:
    async def search(self, query, max_results):
        return [
            SearchHit(
                title="Example",
                url="https://example.org/a#part1",
                snippet="First excerpt",
            ),
            SearchHit(
                title="Duplicate",
                url="https://example.org/a#part2",
                snippet="Second excerpt",
            ),
            SearchHit(
                title="Another source",
                url="https://example.org/b",
                snippet="Short summary",
                raw_content="Extracted page content",
            ),
        ]


def test_evidence_collection():
    request = EvidenceRequest(
        industry="Customer Service AI",
        region="Canada",
        objective="Compare customer service providers",
    )

    service = ResearchService(FakeSearchProvider())
    result = asyncio.run(service.collect(request))

    assert len(result.sources) == 2
    assert result.sources[0].source_id == "S1"
    assert result.sources[1].source_id == "S2"
    assert result.sources[0].evidence_type == "search_snippet"
    assert result.sources[1].evidence_type == "page_extract"


def test_empty_results():
    class EmptyProvider:
        async def search(self, query, max_results):
            return []

    request = EvidenceRequest(
        industry="Customer Service AI",
        region="Canada",
        objective="Compare customer service providers",
    )

    result = asyncio.run(ResearchService(EmptyProvider()).collect(request))

    assert result.sources == []
    assert "No usable sources were found" in result.warnings
