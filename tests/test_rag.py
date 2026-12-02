import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from market_research.evidence_models import EvidenceSource
from market_research.rag import (
    EvidenceVectorStore,
    RagConfigurationError,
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
    def __init__(self):
        self.query_kwargs = None
        self.upserted = []

    async def collection_exists(self, name):
        return True

    async def get_collection(self, name):
        return SimpleNamespace(
            config=SimpleNamespace(
                params=SimpleNamespace(
                    vectors=SimpleNamespace(size=3),
                )
            )
        )

    async def upsert(self, collection_name, points, wait):
        self.upserted.extend(points)

    async def query_points(self, **kwargs):
        self.query_kwargs = kwargs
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
    qdrant = FakeQdrant()
    store = EvidenceVectorStore(
        qdrant=qdrant,
        embeddings=FakeEmbeddings(),
        collection="test",
        vector_size=3,
    )

    result = asyncio.run(
        store.search(
            "customer service automation",
            limit=3,
            research_job_id="job-1",
        )
    )

    condition = qdrant.query_kwargs["query_filter"].must[0]
    assert condition.key == "research_job_id"
    assert condition.match.value == "job-1"

    assert len(result) == 1
    assert result[0].source_id == "S1"
    assert result[0].url == "https://example.org"
    assert result[0].score == 0.91


def make_store(qdrant):
    return EvidenceVectorStore(
        qdrant=qdrant,
        embeddings=FakeEmbeddings(),
        collection="test",
        vector_size=3,
    )


def test_search_requires_job_id():
    with pytest.raises(ValueError):
        asyncio.run(make_store(FakeQdrant()).search("query", research_job_id=" "))


def test_index_tags_points_with_job_id():
    qdrant = FakeQdrant()
    source = EvidenceSource(
        source_id="S1",
        title="Example",
        url="https://example.org",
        snippet="Example snippet",
        excerpt="Example extracted page content",
        evidence_type="page_extract",
        retrieved_at=datetime.now(UTC),
    )
    store = make_store(qdrant)

    asyncio.run(store.index([source], research_job_id="job-1"))
    asyncio.run(store.index([source], research_job_id="job-2"))

    assert [p.payload["research_job_id"] for p in qdrant.upserted] == [
        "job-1",
        "job-2",
    ]
    # Same chunk in two jobs must not overwrite one point.
    assert qdrant.upserted[0].id != qdrant.upserted[1].id


def test_existing_collection_dimension_must_match():
    qdrant = FakeQdrant()

    async def mismatched_collection(name):
        return SimpleNamespace(
            config=SimpleNamespace(
                params=SimpleNamespace(
                    vectors=SimpleNamespace(size=1536),
                )
            )
        )

    qdrant.get_collection = mismatched_collection
    store = EvidenceVectorStore(
        qdrant=qdrant,
        embeddings=FakeEmbeddings(),
        collection="test",
        vector_size=3072,
    )

    with pytest.raises(RagConfigurationError, match="vector size"):
        asyncio.run(store.ensure_collection())
