import asyncio
from types import SimpleNamespace

from market_research.rag import (
    EvidenceVectorStore,
    chunk_text,
)


def test_chunk_text():
    chunks = chunk_text(
        "abcdefghij",
        chunk_size=6,
        overlap=2,
    )

    assert chunks == ["abcdef", "efghij"]


def test_empty_text():
    assert chunk_text("") == []


def test_invalid_overlap():
    import pytest

    with pytest.raises(ValueError):
        chunk_text(
            "hello",
            chunk_size=10,
            overlap=10,
        )


class FakeEmbeddings:
    async def embed(self, texts):
        return [[0.1, 0.2, 0.3] for _ in texts]


class FakeQdrant:
    async def collection_exists(self, name):
        return True

    async def query_points(self, **kwargs):
        return SimpleNamespace(
            points=[
                SimpleNamespace(
                    score=0.91,
                    payload={
                        "source_id": "S1",
                        "title": "Example Report",
                        "url": "https://example.org",
                        "text": "AI support automation",
                        "chunk_index": 0,
                    },
                )
            ]
        )


def test_semantic_search():
    store = EvidenceVectorStore(
        qdrant=FakeQdrant(),
        embeddings=FakeEmbeddings(),
        collection="test",
        vector_size=3,
    )

    result = asyncio.run(
        store.search(
            "customer service automation",
            limit=3,
        )
    )

    assert len(result) == 1
    assert result[0].source_id == "S1"
    assert result[0].url == "https://example.org"
    assert result[0].score == 0.91
