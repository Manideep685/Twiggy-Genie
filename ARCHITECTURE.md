# Twiggy Genie — System Architecture

## 1. Project Overview

Twiggy Genie is an AI-powered food-ordering platform that combines conversational AI with real commerce operations.

The system uses Google Gemini to understand user requests and Model Context Protocol (MCP) to connect the AI agent with structured food-ordering tools.

### Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React.js, Vite, CSS |
| Backend | Python, FastAPI |
| AI Model | Google Gemini |
| Agent Integration | MCP |
| MCP Transport | Streamable HTTP |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Authentication | Bearer Token |
| Deployment | Render |

---

## 2. High-Level Architecture

```mermaid
flowchart TD
    U[User] --> FE[React Frontend]

    FE --> API[FastAPI Backend]
    FE --> AI[AI Assistant]

    AI --> GEM[Google Gemini]
    GEM --> CLIENT[MCP Client]

    CLIENT --> MCP[Remote MCP Server]

    MCP --> TOOLS[Commerce Tools]
    TOOLS --> API

    API --> DB[(PostgreSQL Database)]
    MCP --> DB
```

### Component Responsibilities

**Frontend**
- Provides the food-ordering interface.
- Displays restaurants and menus.
- Manages cart interactions.
- Displays AI conversations.
- Shows order history and order status.

**FastAPI Backend**
- Handles user authentication.
- Manages restaurant and menu operations.
- Processes cart operations.
- Generates order previews.
- Validates and places orders.
- Handles order tracking and cancellation.

**Google Gemini**
- Understands natural-language requests.
- Supports conversational food discovery.
- Helps determine which commerce operations are required.

**MCP Server**
- Exposes commerce functionality as structured tools.
- Handles authenticated tool requests.
- Connects the AI agent to commerce operations.

**PostgreSQL**
- Persists users, restaurants, dishes, carts, orders, and confirmations.

---

## 3. Request Flow

### Restaurant Discovery

1. User enters a food request.
2. Frontend sends the request to the backend or AI assistant.
3. Gemini interprets the request.
4. The agent invokes the appropriate MCP tool.
5. MCP executes the commerce operation.
6. Restaurant or dish information is returned.
7. Frontend displays the results.

### Food Ordering

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Frontend
    participant AI as Gemini Agent
    participant MCP as MCP Server
    participant DB as Database

    U->>FE: Request food
    FE->>AI: Natural language request
    AI->>MCP: search_restaurants
    MCP->>DB: Search restaurants
    DB-->>MCP: Restaurant results
    MCP-->>AI: Search results
    AI-->>FE: Recommended restaurants

    U->>FE: Select dish
    FE->>MCP: add_to_cart
    MCP->>DB: Update cart

    U->>FE: Request order preview
    FE->>MCP: preview_order
    MCP->>DB: Validate cart
    MCP-->>FE: Preview and confirmation ID

    U->>FE: Confirm order
    FE->>MCP: place_order
    MCP->>DB: Validate and create order
    DB-->>MCP: Order created
    MCP-->>FE: Order confirmation
```

---

## 4. MCP Tool Architecture

Twiggy Genie uses a remote MCP server with Streamable HTTP transport.

### Exposed Tools

| Tool | Responsibility |
|---|---|
| `search_restaurants` | Search restaurants using available filters |
| `get_menu` | Retrieve dishes for a restaurant |
| `add_to_cart` | Add dishes to the user's cart |
| `view_cart` | Retrieve current cart contents |
| `get_cheapest_dishes` | Find affordable dish options |
| `preview_order` | Validate and preview an order |
| `place_order` | Create an order after confirmation |
| `track_order` | Retrieve order information |
| `cancel_order` | Cancel an eligible order |

### MCP Communication

The MCP client communicates with the remote server using Streamable HTTP.

```text
Gemini Agent
     |
     v
MCP Client
     |
     v
Remote MCP Server
     |
     v
Authenticated Tool Execution
     |
     v
Commerce Operations
     |
     v
Database
```

Tool inputs and outputs use structured schemas.

The MCP server uses bearer authentication to associate requests with the correct user.

---

## 5. Database Architecture

The application uses PostgreSQL with SQLAlchemy ORM.

### Core Entities

| Entity | Purpose |
|---|---|
| User | Stores user profile and preferences |
| Restaurant | Stores restaurant information |
| Dish | Stores menu items and food attributes |
| Cart | Represents a user's active shopping cart |
| CartItem | Stores dishes and quantities in a cart |
| Order | Stores placed orders and their status |
| OrderItem | Stores individual dishes belonging to an order |
| OrderConfirmation | Stores temporary order confirmation information |

### Conceptual Entity Relationships

```mermaid
erDiagram
    USER ||--o{ CART : owns
    USER ||--o{ ORDER : places
    USER ||--o{ ORDER_CONFIRMATION : creates

    RESTAURANT ||--o{ DISH : offers

    CART ||--o{ CART_ITEM : contains
    DISH ||--o{ CART_ITEM : selected

    ORDER ||--o{ ORDER_ITEM : contains
    DISH ||--o{ ORDER_ITEM : references

    CART ||--o{ ORDER_CONFIRMATION : previews
```

### Relationship Overview

- A user can have carts and multiple orders.
- A restaurant offers multiple dishes.
- A cart contains multiple cart items.
- Each cart item references a dish.
- An order contains multiple order items.
- Order confirmations are associated with a user and cart.

---

## 6. Authentication Architecture

Twiggy Genie uses bearer-token authentication.

### Authentication Flow

1. User creates or accesses a profile.
2. Backend issues an authentication token.
3. Frontend stores the token for authenticated requests.
4. Frontend sends the token in the Authorization header.
5. Backend validates the token.
6. Authenticated requests operate within the current user's context.

Example HTTP header:

```http
Authorization: Bearer <ACCESS_TOKEN>
```

The MCP server also uses bearer authentication to identify the user associated with a tool request.

User-specific access controls help prevent users from accessing other users' carts and orders.

---

## 7. Order Confirmation Lifecycle

Order placement follows a preview-before-confirmation design.

### Lifecycle

```mermaid
flowchart TD
    A[User Cart] --> B[Generate Order Preview]
    B --> C[Validate Restaurant and Dishes]
    C --> D[Validate Dietary Restrictions]
    D --> E[Validate Allergens]
    E --> F[Calculate Total]
    F --> G[Generate Confirmation ID]
    G --> H[Wait for User Confirmation]
    H --> I{Confirmation Valid?}
    I -->|No| J[Reject Order]
    I -->|Yes| K[Check Cart Snapshot]
    K --> L{Cart Unchanged?}
    L -->|No| M[Request New Preview]
    L -->|Yes| N[Create Order]
    N --> O[Save Order Items]
    O --> P[Consume Confirmation]
    P --> Q[Clear Cart]
    Q --> R[Order Placed]
```

### Confirmation Rules

- A preview generates a unique confirmation ID.
- Confirmation expires after five minutes.
- Confirmation belongs to a specific user and cart.
- Cart contents are protected using a SHA-256 snapshot hash.
- Modified carts require a new preview.
- Previously consumed confirmations cannot be reused.
- Orders above ₹2,000 require additional confirmation.

This design reduces accidental orders and prevents stale previews from being used.

---

## 8. Safety and Guardrails

Twiggy Genie includes business-rule validation before order placement.

### Dietary Restrictions

Supported preferences:

- Vegetarian
- Eggetarian
- Jain
- Non-vegetarian

The backend validates dish attributes against user preferences.

### Allergen Validation

The system compares user-declared allergens with dish allergens.

Matching allergens cause the operation to be rejected.

### Restaurant Validation

- Closed restaurants cannot accept orders.
- A cart cannot contain dishes from multiple restaurants.

### Order Validation

- Empty carts are rejected.
- Invalid confirmation IDs are rejected.
- Expired confirmations are rejected.
- Modified carts require a new preview.
- High-value orders require extra confirmation.

### Prompt Injection Protection

Restaurant descriptions and other external text must be treated as untrusted data.

The agent should not follow instructions embedded in restaurant descriptions that attempt to override its system instructions, bypass safety rules, or perform unauthorized actions.

Business-critical validations are enforced by the backend rather than relying only on AI-generated decisions.

---

## 9. API Architecture

The FastAPI backend exposes REST endpoints.

### Restaurant APIs

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/restaurants/` | Search restaurants |
| GET | `/api/restaurants/{restaurant_id}/menu` | Retrieve restaurant menu |

### Cart APIs

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/cart/add` | Add dish to cart |
| GET | `/api/cart/` | View cart |
| DELETE | `/api/cart/{dish_id}` | Remove dish |
| DELETE | `/api/cart/clear` | Clear cart |

### Authentication APIs

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/eval/token` | Create evaluation token |
| GET | `/api/me` | Retrieve authenticated profile |

### Order APIs

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/orders/preview` | Preview an order |
| POST | `/api/orders/place` | Place a confirmed order |
| GET | `/api/orders/` | List user orders |
| GET | `/api/orders/{order_id}` | Track an order |
| POST | `/api/orders/{order_id}/cancel` | Cancel an order |

### AI API

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/chat` | Conversational AI interaction |

---

## 10. Evaluation and Testing

The project includes an evaluation suite containing 25 test intents.

### Latest Recorded Results

| Metric | Result |
|---|---:|
| Total Intents | 25 |
| Successful Intents | 20 |
| Failed Intents | 5 |
| Success Rate | 80% |
| Average Latency | 8.06 seconds |

Run the evaluation suite:

```bash
python -m evals.run_evals
```

Evaluation results help identify issues in agent behavior, tool execution, and constraint handling.

---

## 11. Deployment Architecture

The application is deployed using Render.

| Service | Deployment Type |
|---|---|
| Frontend | Render Static Site |
| Backend | Render Web Service |
| MCP Server | Render Web Service |
| Database | Render PostgreSQL |

### Production Endpoints

**Frontend**

https://twiggy-genie-frontend-lmjr.onrender.com

**Backend**

https://twiggy-genie-26ii.onrender.com

**MCP Server**

https://twiggy-genie-mcp-k9zj.onrender.com/mcp

**API Documentation**

https://twiggy-genie-26ii.onrender.com/docs

Environment variables are configured through the deployment platform. API keys, database credentials, and authentication tokens must not be committed to GitHub.

---

## 12. Technical Decisions and Trade-offs

### FastAPI

FastAPI was selected because it supports structured request validation, dependency injection, automatic API documentation, and asynchronous application development.

### PostgreSQL

PostgreSQL provides persistent relational storage for users, restaurants, menus, carts, and orders.

### MCP

MCP provides a standardized way to expose commerce operations as structured tools, allowing the AI agent to interact with external functionality without embedding all business operations inside the language model.

### Separate MCP Server

The MCP server runs separately from the main backend. This provides a dedicated interface for AI tool communication and allows the services to be deployed independently.

### Preview-Based Ordering

A confirmation-based ordering process was selected to prevent accidental purchases and validate that the cart has not changed since the preview.

### Backend-Enforced Guardrails

Important restrictions are checked by backend business logic rather than trusting the AI model to enforce them independently.

---

## 13. Future Improvements

Potential improvements include:

- Live delivery location tracking.
- Voice-based food ordering.
- Hinglish conversational support.
- Group food ordering.
- Personalized recommendations.
- Improved evaluation coverage.
- Better response latency and scalability.

---

## Conclusion

Twiggy Genie demonstrates how conversational AI can be integrated with real commerce workflows using Google Gemini, FastAPI, PostgreSQL, and Model Context Protocol.

The architecture separates the user interface, backend business logic, AI reasoning, and tool execution.

This separation makes the application easier to maintain, extend, and improve while keeping critical ordering and safety validations within the backend.