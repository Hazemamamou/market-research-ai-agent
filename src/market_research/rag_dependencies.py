import os
from collections.abc import AsyncIterator

from openai import AsyncOpenAI
from qdrant_client import AsyncQdrantClient

from market_research.rag import (
    AzureEmbeddingProvider,
    EvidenceVectorStore,
)


async def get_vector_store() -> AsyncIterator[EvidenceVectorStore]:
    endpoint = os.environ["AZURE_OPENAI_ENDPOINT"]
    api_key = os.environ["AZURE_OPENAI_API_KEY"]
    deployment = os.environ["AZURE_OPENAI_EMBEDDING_DEPLOYMENT"]

    qdrant_url = os.getenv(
        "QDRANT_URL",
        "http://127.0.0.1:6333",
    )

    collection = os.getenv(
        "QDRANT_COLLECTION",
        "market_research_evidence_v1",
    )

    vector_size = int(os.getenv("EMBEDDING_DIMENSIONS", "1536"))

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
