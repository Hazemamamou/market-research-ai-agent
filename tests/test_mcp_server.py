import asyncio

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
    asyncio.run(main())
