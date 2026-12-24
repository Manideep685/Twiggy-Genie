import asyncio
import json
import httpx2

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

MCP_URL = "http://127.0.0.1:8001/mcp"

ACCESS_TOKEN = input("Access token: ").strip()

CONFIRMATION_ID = "13b7560b-1540-4ee0-a7f8-d08c604b499c"


async def main():

    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}"
    }

    async with httpx2.AsyncClient(
        headers=headers,
        timeout=60
    ) as client:

        async with streamable_http_client(
            MCP_URL,
            http_client=client
        ) as (read_stream, write_stream):

            async with ClientSession(
                read_stream,
                write_stream
            ) as session:

                await session.initialize()

                print("Testing direct order placement...")

                result = await session.call_tool(
                    "place_order",
                    {
                        "confirmation_id": CONFIRMATION_ID,
                        "confirm_high_value": False
                    }
                )

                print("\nIs error:", result.is_error)

                for item in result.content:
                    if hasattr(item, "text"):
                        print(item.text)

                if result.structured_content:
                    print(result.structured_content)


asyncio.run(main())