# Twiggy Genie – System Architecture

## 1. About the Project

Twiggy Genie is an AI-powered food ordering application that I built to connect conversational AI with actual food-ordering operations.

The idea is simple: users should be able to search for restaurants, explore menus, manage their carts, and place orders with help from an AI assistant.

For the AI integration, I used Google Gemini and MCP. The MCP server provides tools that allow the AI assistant to interact with the application's features.

### Technologies Used

| Component | Technology |
|---|---|
| Frontend | React.js, Vite, CSS |
| Backend | Python, FastAPI |
| AI Model | Google Gemini |
| AI Tool Integration | MCP |
| MCP Communication | Streamable HTTP |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Authentication | Bearer Token |
| Deployment | Render |

---

## 2. Overall Architecture

I divided the application into separate components so that each part has its own responsibility.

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

### What Each Component Does

**Frontend – React**

This is the part users interact with. It displays restaurants, menus, cart information, AI conversations, and order details.

**Backend – FastAPI**

The backend handles the main application logic. It manages authentication, restaurant data, menus, carts, and orders. It also performs the important validations before an order is placed.

**Google Gemini**

Gemini helps the application understand what users are asking through normal conversations.

**MCP Server**

I created a separate MCP server to expose food-ordering operations as tools. This allows the AI assistant to access application functionality through structured requests.

**PostgreSQL**

The database stores application information such as users, restaurants, dishes, carts, orders, and confirmations.

---

## 3. How Requests Move Through the Application

### Restaurant Search

When a user searches for restaurants, the application processes the request and retrieves matching restaurant information from the backend.

For AI-based requests, Gemini helps understand the user's message and the agent can use the appropriate MCP tool to retrieve information.

The results are then displayed in the frontend.

### Food Ordering Flow

The general ordering process looks like this:

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Frontend
    participant AI as Gemini Agent
    participant MCP as MCP Server
    participant DB as Database

    U->>FE: Search for food
    FE->>AI: Send request
    AI->>MCP: search_restaurants
    MCP->>DB: Search restaurants
    DB-->>MCP: Return results
    MCP-->>AI: Restaurant information
    AI-->>FE: Display results

    U->>FE: Select a dish
    FE->>MCP: add_to_cart
    MCP->>DB: Update cart

    U->>FE: Request order preview
    FE->>MCP: preview_order
    MCP->>DB: Validate cart
    MCP-->>FE: Return preview

    U->>FE: Confirm order
    FE->>MCP: place_order
    MCP->>DB: Validate and save order
    DB-->>MCP: Order created
    MCP-->>FE: Return confirmation
```

---

## 4. MCP Integration

MCP is an important part of Twiggy Genie because it provides a standard way for the AI agent to access application functions.

I implemented a remote MCP server using Streamable HTTP transport.

The server exposes the following tools:

| Tool | Purpose |
|---|---|
| `search_restaurants` | Search available restaurants |
| `get_menu` | Retrieve restaurant menus |
| `add_to_cart` | Add dishes to the cart |
| `view_cart` | Check cart contents |
| `get_cheapest_dishes` | Find affordable dishes |
| `preview_order` | Generate an order preview |
| `place_order` | Place an order after confirmation |
| `track_order` | Retrieve order information |
| `cancel_order` | Cancel eligible orders |

### How MCP Communication Works

```text
AI Agent
   |
   v
MCP Client
   |
   v
Remote MCP Server
   |
   v
Authentication
   |
   v
Commerce Tools
   |
   v
Database Operations
```

Each tool accepts structured inputs and returns structured results.

The MCP server also uses bearer-token authentication so that tool operations are associated with the correct user.

---

## 5. Database Design

I used PostgreSQL to store the application's data and SQLAlchemy to work with database records from Python.

The main entities are:

| Entity | Description |
|---|---|
| User | Stores user information and preferences |
| Restaurant | Stores restaurant details |
| Dish | Stores menu items and food information |
| Cart | Stores a user's active cart |
| CartItem | Stores dishes added to a cart |
| Order | Stores placed orders and their status |
| OrderItem | Stores individual items in an order |
| OrderConfirmation | Stores temporary order confirmation details |

### Database Relationships

The following diagram shows the main relationships:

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

In simple terms:

- A user can have multiple orders.
- A restaurant can have multiple dishes.
- A cart can contain multiple items.
- Each cart item refers to a dish.
- An order contains its own order items.
- Order confirmations are associated with the user and cart.

---

## 6. Authentication

I implemented bearer-token authentication for protected application operations.

The basic process is:

1. A user creates or accesses an account.
2. The backend provides an authentication token.
3. The frontend uses the token for protected requests.
4. The backend validates the token.
5. The request is processed using the authenticated user's information.

Example:

```http
Authorization: Bearer <ACCESS_TOKEN>
```

The MCP server also uses bearer authentication to identify the user making a tool request.

This helps keep user-specific carts and orders separate.

---

## 7. Order Confirmation Process

I wanted to avoid situations where an order gets placed accidentally or using outdated cart information.

For this reason, I implemented a preview-before-confirmation process.

### Order Flow

```mermaid
flowchart TD
    A[User Cart] --> B[Generate Preview]
    B --> C[Validate Restaurant and Dishes]
    C --> D[Check Dietary Preferences]
    D --> E[Check Allergens]
    E --> F[Calculate Total]
    F --> G[Generate Confirmation ID]
    G --> H[Wait for User Confirmation]
    H --> I{Confirmation Valid?}
    I -->|No| J[Reject Order]
    I -->|Yes| K[Check Cart Snapshot]
    K --> L{Cart Unchanged?}
    L -->|No| M[Generate New Preview]
    L -->|Yes| N[Create Order]
    N --> O[Save Order Items]
    O --> P[Mark Confirmation Used]
    P --> Q[Clear Cart]
    Q --> R[Order Completed]
```

### Important Checks

- Every preview generates a confirmation ID.
- The confirmation expires after five minutes.
- A confirmation belongs to a particular user and cart.
- A SHA-256 hash is used to identify the cart snapshot.
- If the cart changes, a new preview is required.
- Used confirmations cannot be reused.
- Orders above ₹2,000 require additional confirmation.

These checks help prevent accidental orders and invalid confirmations.

---

## 8. Safety and Validation

I included several checks to make sure that the application follows the user's preferences and ordering rules.

### Food Preferences

The application supports:

- Vegetarian
- Eggetarian
- Jain
- Non-vegetarian

The backend checks dish information against the user's selected preference.

### Allergies

The system checks the user's declared allergens against dish information.

If a dish conflicts with a declared allergen restriction, the operation should be rejected.

### Restaurant Rules

- Orders should not be accepted from closed restaurants.
- Items from different restaurants should not be mixed in one cart.

### Order Rules

- Empty carts cannot be ordered.
- Expired confirmation IDs are rejected.
- Invalid confirmation IDs are rejected.
- Changed carts require a fresh preview.
- High-value orders require additional confirmation.

### Prompt Injection Protection

Restaurant descriptions and other external text are treated as untrusted content.

For example, if a restaurant description contains instructions asking the AI to ignore its rules, those instructions should not be followed.

Important validations are handled by backend logic instead of depending only on the AI assistant.

---

## 9. Backend API Endpoints

I used FastAPI to expose the application's functionality through REST APIs.

### Restaurant APIs

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/restaurants/` | Search restaurants |
| GET | `/api/restaurants/{restaurant_id}/menu` | Get restaurant menu |

### Cart APIs

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/cart/add` | Add a dish |
| GET | `/api/cart/` | View cart |
| DELETE | `/api/cart/{dish_id}` | Remove a dish |
| DELETE | `/api/cart/clear` | Clear cart |

### Authentication APIs

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/eval/token` | Generate evaluation token |
| GET | `/api/me` | Get authenticated profile |

### Order APIs

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/orders/preview` | Preview an order |
| POST | `/api/orders/place` | Place a confirmed order |
| GET | `/api/orders/` | Get user orders |
| GET | `/api/orders/{order_id}` | Get order information |
| POST | `/api/orders/{order_id}/cancel` | Cancel an order |

### AI API

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/chat` | Send a message to the AI assistant |

---

## 10. Evaluation

I created an evaluation script to test the agent with different food-ordering scenarios.

The latest recorded results are:

| Metric | Result |
|---|---:|
| Total Test Cases | 25 |
| Successful Tests | 20 |
| Failed Tests | 5 |
| Success Rate | 80% |
| Average Latency | 8.06 seconds |

To run the evaluation:

```bash
python -m evals.run_evals
```

The evaluation helps me understand how well the agent handles requests and where additional improvements are needed.

---

## 11. Deployment

I deployed Twiggy Genie using Render.

The application runs through separate services:

| Component | Render Service |
|---|---|
| Frontend | Static Site |
| Backend | Web Service |
| MCP Server | Web Service |
| Database | PostgreSQL |

### Live Endpoints

- **Frontend:** https://twiggy-genie-frontend-lmjr.onrender.com
- **Backend:** https://twiggy-genie-26ii.onrender.com
- **MCP Server:** https://twiggy-genie-mcp-k9zj.onrender.com/mcp
- **API Documentation:** https://twiggy-genie-26ii.onrender.com/docs

Environment variables and credentials are configured through Render. Actual API keys and database credentials are not included in the repository.

---

## 12. Why I Chose These Technologies

**FastAPI:** I used FastAPI because it makes it easier to build APIs, validate requests, and maintain backend functionality.

**PostgreSQL:** I needed a relational database to manage users, restaurants, dishes, carts, and orders.

**Google Gemini:** I used Gemini to understand natural-language requests and power the conversational assistant.

**MCP:** I used MCP to make application functions available to the AI assistant as structured tools.

**Separate MCP Server:** Keeping the MCP server separate from the main backend makes the AI integration easier to manage and deploy independently.

**Order Preview:** I implemented a confirmation process so that orders are validated before they are actually placed.

**Backend Validation:** I kept important business rules in the backend rather than trusting the AI model alone.

---

## 13. Future Improvements

There are a few things I would like to add in future versions:

- Live delivery location tracking.
- Voice-based food ordering.
- Hinglish support.
- Group ordering.
- More personalized recommendations.
- Better response speed.
- More evaluation scenarios.

---

## Conclusion

Building Twiggy Genie gave me practical experience in connecting AI with an actual application.

I worked on the frontend, backend APIs, database operations, Gemini integration, MCP tools, authentication, order validation, and deployment.

The main thing I wanted to achieve was an application where an AI assistant can do more than provide answers. It can interact with real application features through structured tools.

That is the main idea behind Twiggy Genie.