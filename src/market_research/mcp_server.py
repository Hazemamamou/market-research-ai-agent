import os

from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

from market_research.rag_dependencies import get_vector_store

mcp = MCPServer("Market Research Evidence")


def authorized_job_id() -> str:
    """Job scope set by the operator who launches this server.

    It is deliberately not a tool argument: the calling model must not
    be able to choose which research job's evidence it can read.
    """
    job_id = os.getenv("MCP_RESEARCH_JOB_ID", "").strip()

    if not job_id:
        raise PermissionError("MCP_RESEARCH_JOB_ID is not configured")

    return job_id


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

    job_id = authorized_job_id()

    async for store in get_vector_store():
        chunks = await store.search(
            query=query,
            limit=limit,
            research_job_id=job_id,
        )

        return [chunk.model_dump() for chunk in chunks]

    raise RuntimeError("Vector store unavailable")


if __name__ == "__main__":
    # Load .env only when run as a server, never on import (e.g. by pytest).
    load_dotenv()
    mcp.run(transport="stdio")
