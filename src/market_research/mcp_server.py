from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

from market_research.rag_dependencies import get_vector_store

load_dotenv()

mcp = MCPServer("Market Research Evidence")


@mcp.tool()
async def search_research_evidence(
    query: str,
    limit: int = 3,
) -> list[dict]:
    """Search previously indexed research evidence.

    Read-only operation. Returns source-linked
    evidence passages, not verified conclusions.
    """
    if not 3 <= len(query.strip()) <= 500:
        raise ValueError("Query length must be 3–500")

    if not 1 <= limit <= 5:
        raise ValueError("Limit must be 1–5")

    async for store in get_vector_store():
        chunks = await store.search(
            query=query,
            limit=limit,
        )

        return [chunk.model_dump() for chunk in chunks]

    raise RuntimeError("Vector store unavailable")


if __name__ == "__main__":
    mcp.run(transport="stdio")
