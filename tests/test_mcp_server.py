import asyncio

from dotenv import load_dotenv
from mcp import Client

from market_research.mcp_server import mcp


async def main():
    async with Client(mcp) as client:
        result = await client.call_tool(
            "search_research_evidence",
            {
                "query": "AI customer service capabilities",
                "limit": 3,
            },
        )

        print(result.structured_content)


if __name__ == "__main__":
    # Manual smoke script against real Azure OpenAI and Qdrant.
    # Requires MCP_RESEARCH_JOB_ID from a previous /research/run response.
    load_dotenv()
    asyncio.run(main())
