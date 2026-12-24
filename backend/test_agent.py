import asyncio
from app.agent import execute_mcp_tool


async def main():

    token = input("Enter your access token: ").strip()

    result = await execute_mcp_tool(
        token,
        "get_menu",
        {"restaurant_id": "R040"}
    )

    print("\n========== RAW MCP MENU ==========")
    print(result)
    print("==================================")


if __name__ == "__main__":
    asyncio.run(main())