# rag.py — Part 1

from typing import Protocol
from uuid import NAMESPACE_URL, uuid5

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncOpenAI,
    RateLimitError,
)
from pydantic import BaseModel
from qdrant_client import AsyncQdrantClient, models

from market_research.evidence_models import EvidenceSource


class EmbeddingProvider(Protocol):
    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class RagConfigurationError(Exception):
    """RAG infrastructure is configured inconsistently."""


class EmbeddingTimeoutError(Exception):
    """The embedding provider did not respond before the deadline."""


class EmbeddingUnavailableError(Exception):
    """The embedding provider could not serve the request."""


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
        try:
            response = await self.client.embeddings.create(
                model=self.deployment,
                input=texts,
            )
        except APITimeoutError as exc:
            raise EmbeddingTimeoutError("Embedding request timed out") from exc
        except APIStatusError as exc:
            error_code = getattr(exc, "code", None)

            if exc.status_code == 404 and error_code == "DeploymentNotFound":
                raise RagConfigurationError(
                    "Configured Azure OpenAI embedding deployment was not found"
                ) from exc

            raise EmbeddingUnavailableError(
                "Azure OpenAI embedding request failed"
            ) from exc
        except (APIConnectionError, RateLimitError) as exc:
            raise EmbeddingUnavailableError(
                "Azure OpenAI embedding request failed"
            ) from exc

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


JOB_ID_FIELD = "research_job_id"


def job_filter(research_job_id: str) -> models.Filter:
    """Server-side Qdrant filter restricting results to one research job."""
    if not research_job_id.strip():
        raise ValueError("research_job_id is required")

    return models.Filter(
        must=[
            models.FieldCondition(
                key=JOB_ID_FIELD,
                match=models.MatchValue(value=research_job_id),
            )
        ]
    )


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

        if exists:
            collection = await self.qdrant.get_collection(self.collection)
            vectors = collection.config.params.vectors

            if isinstance(vectors, dict) or vectors.size != self.vector_size:
                actual_size = "named" if isinstance(vectors, dict) else vectors.size
                raise RagConfigurationError(
                    "Qdrant collection vector size does not match "
                    f"EMBEDDING_DIMENSIONS (collection={actual_size}, "
                    f"configured={self.vector_size})"
                )
        else:
            await self.qdrant.create_collection(
                collection_name=self.collection,
                vectors_config=models.VectorParams(
                    size=self.vector_size,
                    distance=models.Distance.COSINE,
                ),
            )

            await self.qdrant.create_payload_index(
                collection_name=self.collection,
                field_name=JOB_ID_FIELD,
                field_schema=models.PayloadSchemaType.KEYWORD,
            )

    async def index(
        self,
        sources: list[EvidenceSource],
        *,
        research_job_id: str,
    ) -> int:
        if not research_job_id.strip():
            raise ValueError("research_job_id is required")

        documents = []

        for source in sources:
            # MVP: index extracted text, not search snippets.
            if source.evidence_type != "page_extract":
                continue

            for index, text in enumerate(chunk_text(source.excerpt)):
                documents.append((source, index, text))

        if not documents:
            return 0

        # Validate Qdrant before paying for an embedding request.
        await self.ensure_collection()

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
                    # Job ID keeps identical chunks from different
                    # jobs from overwriting each other's payload.
                    f"{research_job_id}:{source.url}:{index}:{text}",
                )
            )

            points.append(
                models.PointStruct(
                    id=point_id,
                    vector=vector,
                    payload={
                        JOB_ID_FIELD: research_job_id,
                        "source_id": source.source_id,
                        "title": source.title,
                        "url": str(source.url),
                        "text": text,
                        "chunk_index": index,
                    },
                )
            )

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
        *,
        research_job_id: str,
    ) -> list[RetrievedChunk]:
        query_filter = job_filter(research_job_id)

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
            query_filter=query_filter,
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
