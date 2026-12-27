# Twiggy Genie – Project Demo Script

## 1. Introduction (30 seconds)

Hello everyone. My project is **Twiggy Genie**, an AI-powered food ordering platform.

The goal of this project is to make food ordering easier through a conversational AI agent. Instead of manually searching through restaurants and menus, users can interact with an AI assistant to discover restaurants, explore dishes, manage their cart, and place orders.

The application combines a food-ordering backend, an AI agent, and a remote MCP server.

## 2. Live Application Demo (1–2 minutes)

First, let me show you the live application.

The user can log in and access the food-ordering interface.

I'll search for restaurants in Hyderabad.

The application displays available restaurants along with their details. When I select a restaurant, I can view its menu and explore the available dishes.

Now I'll add a dish to my cart.

The cart updates with the selected item and its price. Users can review their selections before proceeding.

Next, I'll preview the order.

The application provides an order preview before the final confirmation. This gives the user an opportunity to review the order before placing it.

Once the user confirms, the order is placed successfully.

Users can also visit the My Orders section to view their orders, check their saved order status, and cancel eligible orders.

## 3. AI Agent and MCP Integration (45 seconds)

One of the main features of Twiggy Genie is its AI agent.

The agent uses the Gemini API to understand user requests and interact with the food-ordering system.

For example, a user can ask for vegetarian restaurants, search for dishes, or request recommendations within a budget.

For tool integration, I implemented a remote MCP server using Streamable HTTP transport.

It exposes typed tools such as:

- `search_restaurants`
- `get_menu`
- `get_cheapest_dishes`
- `add_to_cart`
- `view_cart`
- `preview_order`
- `place_order`
- `track_order`
- `cancel_order`

This allows the AI agent to interact with the commerce backend through structured tools instead of relying only on conversational responses.

## 4. Safety and Order Confirmation (45 seconds)

Safety is an important part of this project.

The system considers user preferences such as dietary requirements and allergies.

The order confirmation flow is designed to prevent accidental purchases.

Before placing an order, the system generates a confirmation ID linked to the cart snapshot. The confirmation expires after five minutes.

The user must explicitly confirm the preview before the order can be placed.

Additional confirmation is required for orders above ₹2,000.

The system also includes protections against malicious instructions embedded in restaurant descriptions.

## 5. Architecture and Technology Stack (40 seconds)

The project uses the following technologies:

- **Frontend:** React, Vite, JavaScript and CSS.
- **Backend:** Python and FastAPI.
- **Database:** PostgreSQL.
- **AI:** Google Gemini API.
- **Agent integration:** MCP with Streamable HTTP.
- **Deployment:** Render.

The React frontend communicates with the FastAPI backend. The AI agent uses the MCP server to access structured commerce tools, while PostgreSQL stores application data.

The frontend, backend, and MCP server are deployed separately.

## 6. Evaluation Results (30 seconds)

I also created an evaluation script to test the agent against different food-ordering scenarios.

My latest evaluation result was:

- Total test cases: 25
- Successful cases: 20
- Success rate: 80%
- Average latency: 8.06 seconds

Five test cases did not pass. These results helped identify areas that need further improvement, particularly around handling more complex user requests and edge cases.

## 7. Conclusion (20 seconds)

To conclude, Twiggy Genie combines AI-powered conversations with real food-ordering operations.

My main focus was to build an end-to-end system with structured MCP tools, order confirmation, user preferences, and safety guardrails.

Thank you for your time. I'm happy to answer any questions.

---

## Live Project Links

- Frontend: https://twiggy-genie-frontend-lmjr.onrender.com
- Backend API: https://twiggy-genie-26ii.onrender.com
- API Documentation: https://twiggy-genie-26ii.onrender.com/docs
- MCP Server: https://twiggy-genie-mcp-k9zj.onrender.com/mcp
- GitHub: https://github.com/Manideep685/Twiggy-Genie