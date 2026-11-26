import asyncio
import json

import httpx
import pytest

from src.market_research.search_provider import (
    SearchInvalidResponseError,
    SearchRateLimitError,
    TavilySearchProvider,
)


def test_search_parses_results():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer test-key"

        payload = json.loads(request.content)

        assert payload["include_raw_content"] == "markdown"

        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "title": "Example",
                        "url": "https://example.org/a",
                        "content": "A short summary",
                        "raw_content": "Extracted page text",
                    }
                ]
            },
        )

    async def run():
        transport = httpx.MockTransport(handler)

        async with httpx.AsyncClient(
            transport=transport,
        ) as client:
            provider = TavilySearchProvider(
                client,
                "test-key",
            )
            return await provider.search("AI market", 3)

    results = asyncio.run(run())

    assert len(results) == 1
    assert results[0].title == "Example"


def test_rate_limit():
    async def run():
        transport = httpx.MockTransport(lambda request: httpx.Response(429))

        async with httpx.AsyncClient(
            transport=transport,
        ) as client:
            provider = TavilySearchProvider(client, "key")
            await provider.search("AI market", 3)

    with pytest.raises(SearchRateLimitError):
        asyncio.run(run())


def test_invalid_provider_response():
    async def run():
        transport = httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={"unexpected": []},
            )
        )

        async with httpx.AsyncClient(
            transport=transport,
        ) as client:
            provider = TavilySearchProvider(client, "key")
            await provider.search("AI market", 3)

    with pytest.raises(SearchInvalidResponseError):
        asyncio.run(run())
