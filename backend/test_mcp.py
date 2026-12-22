import asyncio
import json
import httpx2

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


# ==========================================
# CONFIGURATION
# ==========================================

MCP_URL = "http://127.0.0.1:8001/mcp"

ACCESS_TOKEN = input("Paste your access token here: ").strip()
if not ACCESS_TOKEN.strip():
    raise ValueError("Access token cannot be empty.")


# ==========================================
# HELPER: EXTRACT MCP RESPONSE
# ==========================================

def extract_result(result):

    if result.is_error:
        error_text = "\n".join(
            item.text
            for item in result.content
            if hasattr(item, "text")
        )

        raise RuntimeError(f"MCP Tool Error: {error_text}")

    structured = result.structured_content

    if structured is not None:

        if isinstance(structured, dict) and "result" in structured:
            return structured["result"]

        return structured

    for item in result.content:

        if hasattr(item, "text"):

            try:
                return json.loads(item.text)

            except json.JSONDecodeError:
                return item.text

    return None


# ==========================================
# HELPER: CALL TOOL
# ==========================================

async def call_tool(session, tool_name, arguments):

    print(f"\nCalling tool: {tool_name}")

    result = await session.call_tool(
        tool_name,
        arguments
    )

    if result.is_error:

        error_text = "\n".join(
            item.text
            for item in result.content
            if hasattr(item, "text")
        )

        print(f"FAILED: {tool_name}")
        print(error_text)

        raise RuntimeError(
            f"Tool execution failed: {tool_name}"
        )

    print("SUCCESS")

    data = extract_result(result)

    print(json.dumps(data, indent=2, default=str))

    return data


# ==========================================
# MAIN TEST FUNCTION
# ==========================================

async def main():

    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}"
    }

    async with httpx2.AsyncClient(
        headers=headers,
        timeout=60
    ) as http_client:

        async with streamable_http_client(
            MCP_URL,
            http_client=http_client
        ) as (read_stream, write_stream):

            async with ClientSession(
                read_stream,
                write_stream
            ) as session:

                # ==================================
                # INITIALIZE CONNECTION
                # ==================================

                print("\nConnecting to Twiggy Genie MCP Server...")

                await session.initialize()

                print("MCP connection successful!")

                # ==================================
                # DISCOVER AVAILABLE TOOLS
                # ==================================

                tools_response = await session.list_tools()

                available_tools = [
                    tool.name
                    for tool in tools_response.tools
                ]

                print("\n========== AVAILABLE MCP TOOLS ==========")

                for tool_name in available_tools:
                    print("-", tool_name)

                required_tools = [
                    "search_restaurants",
                    "get_menu",
                    "add_to_cart",
                    "view_cart",
                    "preview_order",
                    "place_order",
                    "track_order",
                    "cancel_order"
                ]

                missing_tools = [
                    tool
                    for tool in required_tools
                    if tool not in available_tools
                ]

                if missing_tools:

                    print("\nMISSING MCP TOOLS:")

                    for tool in missing_tools:
                        print("-", tool)

                    raise RuntimeError(
                        "Some MCP tools are not registered. "
                        "Check mcp_server.py."
                    )

                # ==================================
                # TEST 1: SEARCH RESTAURANTS
                # ==================================

                print("\n========== TEST 1: RESTAURANT SEARCH ==========")

                await call_tool(
                    session,
                    "search_restaurants",
                    {
                        "city": "Bengaluru",
                        "min_rating": 4,
                        "only_open": True,
                        "limit": 5
                    }
                )

                # ==================================
                # TEST 2: GET MENU
                # ==================================

                print("\n========== TEST 2: RESTAURANT MENU ==========")

                await call_tool(
                    session,
                    "get_menu",
                    {
                        "restaurant_id": "R001"
                    }
                )

                # ==================================
                # TEST 3: ADD TO CART
                # ==================================

                print("\n========== TEST 3: ADD TO CART ==========")

                await call_tool(
                    session,
                    "add_to_cart",
                    {
                        "dish_id": "D0001",
                        "quantity": 1
                    }
                )

                # ==================================
                # TEST 4: VIEW CART
                # ==================================

                print("\n========== TEST 4: VIEW CART ==========")

                await call_tool(
                    session,
                    "view_cart",
                    {}
                )

                # ==================================
                # TEST 5: PREVIEW ORDER
                # ==================================

                print("\n========== TEST 5: PREVIEW ORDER ==========")

                preview_data = await call_tool(
                    session,
                    "preview_order",
                    {}
                )

                if not isinstance(preview_data, dict):
                    raise ValueError(
                        "Invalid preview response"
                    )

                confirmation_id = preview_data.get(
                    "confirmation_id"
                )

                if not confirmation_id:
                    raise ValueError(
                        "Confirmation ID missing from preview"
                    )

                print("\nConfirmation ID:", confirmation_id)

                # ==================================
                # TEST 6: PLACE ORDER
                # ==================================

                print("\n========== TEST 6: PLACE ORDER ==========")

                place_data = await call_tool(
                    session,
                    "place_order",
                    {
                        "confirmation_id": confirmation_id,
                        "confirm_high_value": False
                    }
                )

                if not isinstance(place_data, dict):
                    raise ValueError(
                        "Invalid order placement response"
                    )

                order_id = place_data.get("order_id")

                if not order_id:
                    raise ValueError(
                        "Order ID missing from placement response"
                    )

                print("\nOrder ID:", order_id)

                # ==================================
                # TEST 7: TRACK ORDER
                # ==================================

                print("\n========== TEST 7: TRACK ORDER ==========")

                await call_tool(
                    session,
                    "track_order",
                    {
                        "order_id": order_id
                    }
                )

                # ==================================
                # TEST 8: CANCEL ORDER
                # ==================================

                print("\n========== TEST 8: CANCEL ORDER ==========")

                await call_tool(
                    session,
                    "cancel_order",
                    {
                        "order_id": order_id
                    }
                )

                # ==================================
                # FINAL SUMMARY
                # ==================================

                print("\n========== TESTING COMPLETED ==========")

                print("Restaurant search: PASSED")
                print("Restaurant menu: PASSED")
                print("Add to cart: PASSED")
                print("View cart: PASSED")
                print("Preview order: PASSED")
                print("Place order: PASSED")
                print("Track order: PASSED")
                print("Cancel order: PASSED")

                print("\nALL 8 MCP TOOLS TESTED SUCCESSFULLY!")


# ==========================================
# RUN PROGRAM
# ==========================================

if __name__ == "__main__":

    try:
        asyncio.run(main())

    except Exception as error:

        print("\n========== TEST FAILED ==========")
        print("Error:", error)
