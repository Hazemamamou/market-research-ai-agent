from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit

from market_research.evidence_models import (
    EvidenceRequest,
    EvidenceResponse,
    EvidenceSource,
)
from market_research.search_provider import SearchProvider


class ResearchService:
    def __init__(self, provider: SearchProvider) -> None:
        self.provider = provider

    async def collect(
        self,
        request: EvidenceRequest,
    ) -> EvidenceResponse:

        # 1. Build a bounded search query.
        query = (f"{request.industry} {request.region} {request.objective}")[:350]

        # 2. Call the external provider.
        hits = await self.provider.search(
            query,
            request.max_sources,
        )

        # 3. Normalize and deduplicate.
        seen: set[str] = set()
        sources: list[EvidenceSource] = []
        retrieved_at = datetime.now(timezone.utc)

        for hit in hits:
            # Ignore URL fragments when comparing pages.
            parts = urlsplit(str(hit.url))
            url = urlunsplit(
                (
                    parts.scheme,
                    parts.netloc,
                    parts.path,
                    parts.query,
                    "",
                )
            )

            if url in seen:
                continue

            snippet = hit.snippet.strip()[:500]
            page_text = (hit.raw_content or "").strip()

            excerpt = page_text[:1500] if page_text else snippet

            if not excerpt:
                continue

            seen.add(url)

            sources.append(
                EvidenceSource(
                    source_id=f"S{len(sources) + 1}",
                    title=hit.title.strip(),
                    url=url,
                    snippet=snippet,
                    excerpt=excerpt,
                    evidence_type=("page_extract" if page_text else "search_snippet"),
                    retrieved_at=retrieved_at,
                    published_date=hit.published_date,
                )
            )

            if len(sources) >= request.max_sources:
                break

        # 4. Explicitly report limitations.
        warnings = []

        if not sources:
            warnings.append("No usable sources were found")

        if any(source.evidence_type == "search_snippet" for source in sources):
            warnings.append("Search snippets are not verified page content")

        return EvidenceResponse(
            query=query,
            sources=sources,
            warnings=warnings,
        )
