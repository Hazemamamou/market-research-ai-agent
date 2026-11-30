# rag.py — Part 1

from typing import Protocol
from uuid import NAMESPACE_URL, uuid5

from openai import AsyncOpenAI
from pydantic import BaseModel
from qdrant_client import AsyncQdrantClient, models

from market_research.evidence_models import EvidenceSource


class EmbeddingProvider(Protocol):
    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class AzureEmbeddingProvider:
    def __init__(
        self,
        client: AsyncOpenAI,
        deployment: str,
    ):
        self.client = client
        self.deployment = deployment

    async def embed(
        self,
        texts: list[str],
    ) -> list[list[float]]:
        response = await self.client.embeddings.create(
            model=self.deployment,
            input=texts,
        )

        return [
            item.embedding
            for item in sorted(
                response.data,
                key=lambda item: item.index,
            )
        ]


class RetrievedChunk(BaseModel):
    source_id: str
    title: str
    url: str
    text: str
    score: float
    chunk_index: int


def chunk_text(
    text: str,
    chunk_size: int = 800,
    overlap: int = 100,
) -> list[str]:
    if chunk_size <= 0 or not 0 <= overlap < chunk_size:
        raise ValueError("Invalid chunk settings")

    text = text.strip()

    if not text:
        return []

    chunks = []
    step = chunk_size - overlap

    for start in range(0, len(text), step):
        chunk = text[start : start + chunk_size]

        if chunk:
            chunks.append(chunk)

        if start + chunk_size >= len(text):
            break

    return chunks


class EvidenceVectorStore:
    def __init__(
        self,
        qdrant: AsyncQdrantClient,
        embeddings: EmbeddingProvider,
        collection: str,
        vector_size: int = 1536,
    ):
        self.qdrant = qdrant
        self.embeddings = embeddings
        self.collection = collection
        self.vector_size = vector_size

    async def ensure_collection(self) -> None:
        exists = await self.qdrant.collection_exists(self.collection)

        if not exists:
            await self.qdrant.create_collection(
                collection_name=self.collection,
                vectors_config=models.VectorParams(
                    size=self.vector_size,
                    distance=models.Distance.COSINE,
                ),
            )

    async def index(
        self,
        sources: list[EvidenceSource],
    ) -> int:
        documents = []

        for source in sources:
            # MVP: index extracted text, not search snippets.
            if source.evidence_type != "page_extract":
                continue

            for index, text in enumerate(chunk_text(source.excerpt)):
                documents.append((source, index, text))

        if not documents:
            return 0

        vectors = await self.embeddings.embed([text for _, _, text in documents])

        if len(vectors) != len(documents):
            raise ValueError("Embedding count mismatch")

        points = []

        for (source, index, text), vector in zip(documents, vectors, strict=True):
            if len(vector) != self.vector_size:
                raise ValueError("Embedding dimension mismatch")

            point_id = str(
                uuid5(
                    NAMESPACE_URL,
                    f"{source.url}:{index}:{text}",
                )
            )

            points.append(
                models.PointStruct(
                    id=point_id,
                    vector=vector,
                    payload={
                        "source_id": source.source_id,
                        "title": source.title,
                        "url": str(source.url),
                        "text": text,
                        "chunk_index": index,
                    },
                )
            )

        await self.ensure_collection()

        await self.qdrant.upsert(
            collection_name=self.collection,
            points=points,
            wait=True,
        )

        return len(points)

    async def search(
        self,
        query: str,
        limit: int = 5,
    ) -> list[RetrievedChunk]:
        if not query.strip():
            raise ValueError("Search query cannot be empty")

        if not 1 <= limit <= 10:
            raise ValueError("Limit must be between 1 and 10")

        # No collection means no indexed evidence yet.
        if not await self.qdrant.collection_exists(self.collection):
            return []

        vectors = await self.embeddings.embed([query])

        if len(vectors) != 1:
            raise ValueError("Expected one query embedding")

        if len(vectors[0]) != self.vector_size:
            raise ValueError("Embedding dimension mismatch")

        result = await self.qdrant.query_points(
            collection_name=self.collection,
            query=vectors[0],
            limit=limit,
            with_payload=True,
        )

        return [
            RetrievedChunk(
                source_id=str(hit.payload["source_id"]),
                title=str(hit.payload["title"]),
                url=str(hit.payload["url"]),
                text=str(hit.payload["text"]),
                score=hit.score,
                chunk_index=int(hit.payload["chunk_index"]),
            )
            for hit in result.points
            if hit.payload is not None
        ]
