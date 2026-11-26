from typing import Protocol

import httpx
from pydantic import ValidationError

from market_research.evidence_models import SearchHit


# 1. PROVIDER INTERFACE
class SearchProvider(Protocol):
    async def search(
        self,
        query: str,
        max_results: int,
    ) -> list[SearchHit]: ...


# 2. CUSTOM ERRORS
class SearchTimeoutError(Exception):
    pass


class SearchUnavailableError(Exception):
    pass


class SearchRateLimitError(Exception):
    pass


class SearchInvalidResponseError(Exception):
    pass


# 3. TAVILY IMPLEMENTATION
class TavilySearchProvider:
    def __init__(
        self,
        client: httpx.AsyncClient,
        api_key: str,
    ) -> None:
        self.client = client
        self.api_key = api_key

    async def search(
        self,
        query: str,
        max_results: int,
    ) -> list[SearchHit]:
        try:
            response = await self.client.post(
                "https://api.tavily.com/search",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "query": query,
                    "search_depth": "basic",
                    "max_results": max_results,
                    "include_answer": False,
                    "include_raw_content": "markdown",
                    "include_published_date": True,
                },
            )

        except httpx.TimeoutException as exc:
            raise SearchTimeoutError("Search timed out") from exc

        except httpx.RequestError as exc:
            raise SearchUnavailableError("Search connection failed") from exc

        if response.status_code == 429:
            raise SearchRateLimitError("Search rate limit reached")

        if response.status_code != 200:
            raise SearchUnavailableError("Search provider failed")

        try:
            payload = response.json()
        except ValueError as exc:
            raise SearchInvalidResponseError("Invalid search JSON") from exc

        if not isinstance(payload, dict) or not isinstance(
            payload.get("results"), list
        ):
            raise SearchInvalidResponseError("Missing search results list")

        hits: list[SearchHit] = []

        for item in payload["results"]:
            if not isinstance(item, dict):
                continue

            try:
                hits.append(
                    SearchHit.model_validate(
                        {
                            "title": item.get("title"),
                            "url": item.get("url"),
                            "snippet": item.get("content") or "",
                            "raw_content": item.get("raw_content"),
                            "published_date": item.get("published_date"),
                        }
                    )
                )
            except ValidationError:
                continue

        return hits
