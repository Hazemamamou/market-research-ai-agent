import os
from collections.abc import AsyncIterator

from openai import AsyncOpenAI
from qdrant_client import AsyncQdrantClient

from market_research.rag import (
    AzureEmbeddingProvider,
    EvidenceVectorStore,
    RagConfigurationError,
)


async def get_vector_store() -> AsyncIterator[EvidenceVectorStore]:
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "").strip()
    api_key = os.getenv("AZURE_OPENAI_API_KEY", "").strip()
    deployment = os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "").strip()

    if not endpoint or not api_key or not deployment:
        raise RagConfigurationError("Azure OpenAI embedding settings are incomplete")

    if not endpoint.startswith("https://"):
        raise RagConfigurationError("Invalid Azure OpenAI endpoint")

    qdrant_url = os.getenv(
        "QDRANT_URL",
        "http://127.0.0.1:6333",
    )

    collection = os.getenv(
        "QDRANT_COLLECTION",
        "market_research_evidence_v1",
    )

    try:
        vector_size = int(os.getenv("EMBEDDING_DIMENSIONS", "1536"))
    except ValueError as exc:
        raise RagConfigurationError("EMBEDDING_DIMENSIONS must be an integer") from exc

    if vector_size <= 0:
        raise RagConfigurationError("EMBEDDING_DIMENSIONS must be positive")

    async with AsyncOpenAI(
        base_url=f"{endpoint.rstrip('/')}/openai/v1/",
        api_key=api_key,
        timeout=15.0,
        max_retries=1,
    ) as openai_client:
        qdrant = AsyncQdrantClient(url=qdrant_url)

        try:
            embeddings = AzureEmbeddingProvider(
                openai_client,
                deployment,
            )

            yield EvidenceVectorStore(
                qdrant=qdrant,
                embeddings=embeddings,
                collection=collection,
                vector_size=vector_size,
            )
        finally:
            await qdrant.close()
