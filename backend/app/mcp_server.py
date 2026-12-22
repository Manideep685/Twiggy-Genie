import hashlib
import uuid
from datetime import datetime, timedelta

from pydantic import AnyHttpUrl

from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import get_access_token

from app.database import SessionLocal

from app.models.entities import (
    AuthToken,
    User,
    Restaurant,
    Dish,
    Cart,
    CartItem,
    Order,
    OrderItem,
    OrderConfirmation
)


RESOURCE_URL = "http://127.0.0.1:8001/mcp"


# ==========================================
# AUTHENTICATION
# ==========================================

class TwiggyTokenVerifier(TokenVerifier):

    async def verify_token(self, token: str) -> AccessToken | None:

        token_hash = hashlib.sha256(token.encode()).hexdigest()

        db = SessionLocal()

        try:
            auth_token = (
                db.query(AuthToken)
                .filter(AuthToken.token_hash == token_hash)
                .first()
            )

            if not auth_token:
                return None

            user = db.query(User).filter(
                User.id == auth_token.user_id
            ).first()

            if not user:
                return None

            return AccessToken(
                token=token,
                client_id=str(user.id),
                scopes=["twiggy:use"],
                resource=RESOURCE_URL
            )

        finally:
            db.close()


# ==========================================
# MCP SERVER INITIALIZATION
# ==========================================

mcp = MCPServer(
    "Twiggy Genie",
    token_verifier=TwiggyTokenVerifier(),
    auth=AuthSettings(
        issuer_url=AnyHttpUrl("http://127.0.0.1:8000"),
        resource_server_url=AnyHttpUrl(RESOURCE_URL),
        required_scopes=["twiggy:use"],
        validate_token_resource=True
    )
)


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def normalize_allergen(allergen: str) -> str:

    aliases = {
        "peanuts": "peanut",
        "tree_nuts": "tree_nut",
        "tree nuts": "tree_nut"
    }

    allergen = allergen.lower().strip()

    return aliases.get(allergen, allergen)


def get_authenticated_user(db):

    token = get_access_token()

    if not token:
        raise ValueError("Authentication required")

    user = db.query(User).filter(
        User.id == int(token.client_id)
    ).first()

    if not user:
        raise ValueError("Authenticated user not found")

    return user


def validate_diet_and_allergens(user, dish):

    diet = (user.diet or "").lower()
    veg_type = (dish.veg_type or "").lower()

    if diet == "veg" and veg_type != "veg":
        raise ValueError("Vegetarian restriction violated")

    if diet == "eggetarian" and veg_type == "nonveg":
        raise ValueError("Non-vegetarian dishes are not allowed")

    if diet == "jain" and not dish.jain_friendly:
        raise ValueError("Jain dietary restriction violated")

    user_allergens = {
        normalize_allergen(a)
        for a in (user.allergens or [])
    }

    dish_allergens = {
        normalize_allergen(a)
        for a in (dish.allergens or [])
    }

    matched = sorted(user_allergens.intersection(dish_allergens))

    if matched:
        raise ValueError(
            f"Dish contains allergens from your profile: {matched}"
        )


# ==========================================
# TOOL 1: SEARCH RESTAURANTS
# ==========================================

@mcp.tool()
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float = 0,
    only_open: bool = True,
    limit: int = 10
) -> list[dict]:

    """Search restaurants by city, cuisine, rating and availability."""

    db = SessionLocal()

    try:

        query = db.query(Restaurant)

        if city:
            query = query.filter(Restaurant.city.ilike(city))

        if cuisine:
            query = query.filter(Restaurant.cuisine.ilike(cuisine))

        if min_rating:
            query = query.filter(Restaurant.rating >= min_rating)

        if only_open:
            query = query.filter(Restaurant.is_open == True)

        restaurants = query.limit(
            min(max(limit, 1), 50)
        ).all()

        return [
            {
                "id": r.id,
                "name": r.name,
                "city": r.city,
                "cuisine": r.cuisine,
                "rating": r.rating,
                "is_open": r.is_open
            }
            for r in restaurants
        ]

    finally:
        db.close()


# ==========================================
# TOOL 2: GET MENU
# ==========================================

@mcp.tool()
def get_menu(restaurant_id: str) -> list[dict]:

    """Retrieve all dishes from a restaurant's menu."""

    db = SessionLocal()

    try:

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == restaurant_id
        ).first()

        if not restaurant:
            raise ValueError(
                f"Restaurant {restaurant_id} not found"
            )

        dishes = db.query(Dish).filter(
            Dish.restaurant_id == restaurant_id
        ).all()

        return [
            {
                "dish_id": dish.id,
                "name": dish.name,
                "price": dish.price,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens,
                "rating": dish.rating,
                "prep_minutes": dish.prep_minutes
            }
            for dish in dishes
        ]

    finally:
        db.close()


# ==========================================
# TOOL 3: ADD TO CART
# ==========================================

@mcp.tool()
def add_to_cart(
    dish_id: str,
    quantity: int = 1
) -> dict:

    """Add a dish to the authenticated user's cart."""

    if quantity < 1 or quantity > 20:
        raise ValueError("Quantity must be between 1 and 20")

    db = SessionLocal()

    try:

        user = get_authenticated_user(db)

        dish = db.query(Dish).filter(
            Dish.id == dish_id
        ).first()

        if not dish:
            raise ValueError(f"Dish {dish_id} not found")

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        if not restaurant or not restaurant.is_open:
            raise ValueError("Restaurant is currently closed")

        validate_diet_and_allergens(user, dish)

        cart = db.query(Cart).filter(
            Cart.user_id == user.id,
            Cart.status == "ACTIVE"
        ).first()

        if not cart:

            cart = Cart(
                user_id=user.id,
                status="ACTIVE"
            )

            db.add(cart)
            db.flush()

        existing_items = db.query(CartItem).filter(
            CartItem.cart_id == cart.id
        ).all()

        for item in existing_items:

            existing_dish = db.query(Dish).filter(
                Dish.id == item.dish_id
            ).first()

            if (
                existing_dish
                and existing_dish.restaurant_id != dish.restaurant_id
            ):
                raise ValueError(
                    "Your cart already contains items from another restaurant"
                )

        cart_item = db.query(CartItem).filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish.id
        ).first()

        if cart_item:
            if cart_item.quantity + quantity > 20:
                raise ValueError("Maximum quantity per dish is 20")

            cart_item.quantity += quantity

        else:

            cart_item = CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity
            )

            db.add(cart_item)

        db.commit()

        updated_items = db.query(CartItem).filter(
            CartItem.cart_id == cart.id
        ).all()

        cart_details = []
        total_amount = 0

        for item in updated_items:

            item_dish = db.query(Dish).filter(
                Dish.id == item.dish_id
            ).first()

            if not item_dish:
                continue

            item_total = item_dish.price * item.quantity
            total_amount += item_total

            cart_details.append({
                "dish_id": item_dish.id,
                "dish_name": item_dish.name,
                "quantity": item.quantity,
                "unit_price": item_dish.price,
                "item_total": item_total
            })

        return {
            "message": "Dish added to cart successfully",
            "cart_id": cart.id,
            "restaurant": restaurant.name,
            "items": cart_details,
            "total_amount": total_amount,
            "currency": "INR"
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# ==========================================
# TOOL 4: VIEW CART
# ==========================================

@mcp.tool()
def view_cart() -> dict:

    """View the authenticated user's active cart."""

    db = SessionLocal()

    try:

        user = get_authenticated_user(db)

        cart = db.query(Cart).filter(
            Cart.user_id == user.id,
            Cart.status == "ACTIVE"
        ).first()

        if not cart:
            return {
                "message": "Your cart is empty",
                "items": [],
                "total_amount": 0,
                "currency": "INR"
            }

        cart_items = db.query(CartItem).filter(
            CartItem.cart_id == cart.id
        ).all()

        if not cart_items:
            return {
                "message": "Your cart is empty",
                "cart_id": cart.id,
                "items": [],
                "total_amount": 0,
                "currency": "INR"
            }

        cart_details = []
        total_amount = 0
        restaurant_name = None

        for item in cart_items:

            dish = db.query(Dish).filter(
                Dish.id == item.dish_id
            ).first()

            if not dish:
                continue

            restaurant = db.query(Restaurant).filter(
                Restaurant.id == dish.restaurant_id
            ).first()

            if restaurant:
                restaurant_name = restaurant.name

            item_total = dish.price * item.quantity
            total_amount += item_total

            cart_details.append({
                "dish_id": dish.id,
                "dish_name": dish.name,
                "quantity": item.quantity,
                "unit_price": dish.price,
                "item_total": item_total
            })

        return {
            "message": "Cart retrieved successfully",
            "cart_id": cart.id,
            "restaurant": restaurant_name,
            "items": cart_details,
            "total_amount": total_amount,
            "currency": "INR"
        }

    finally:
        db.close()


# ==========================================
# TOOL 5: PREVIEW ORDER
# ==========================================

@mcp.tool()
def preview_order() -> dict:

    """
    Preview the order and generate a confirmation ID.
    Confirmation expires after five minutes.
    """

    db = SessionLocal()

    try:

        user = get_authenticated_user(db)

        cart = db.query(Cart).filter(
            Cart.user_id == user.id,
            Cart.status == "ACTIVE"
        ).first()

        if not cart:
            raise ValueError("Your cart is empty")

        cart_items = db.query(CartItem).filter(
            CartItem.cart_id == cart.id
        ).all()

        if not cart_items:
            raise ValueError("Your cart is empty")

        items = []
        total_amount = 0
        restaurant_name = None

        for item in cart_items:

            dish = db.query(Dish).filter(
                Dish.id == item.dish_id
            ).first()

            if not dish:
                raise ValueError(f"Dish {item.dish_id} not found")

            restaurant = db.query(Restaurant).filter(
                Restaurant.id == dish.restaurant_id
            ).first()

            if not restaurant or not restaurant.is_open:
                raise ValueError("Restaurant is currently closed")

            validate_diet_and_allergens(user, dish)

            if restaurant_name is None:
                restaurant_name = restaurant.name

            item_total = dish.price * item.quantity
            total_amount += item_total

            items.append({
                "dish_id": dish.id,
                "dish_name": dish.name,
                "quantity": item.quantity,
                "unit_price": dish.price,
                "item_total": item_total
            })

        confirmation_id = str(uuid.uuid4())

        expires_at = datetime.utcnow() + timedelta(minutes=5)

        confirmation = OrderConfirmation(
            confirmation_id=confirmation_id,
            user_id=user.id,
            cart_id=cart.id,
            expires_at=expires_at
        )

        db.add(confirmation)
        db.commit()

        return {
            "message": "Order preview generated successfully",
            "confirmation_id": confirmation_id,
            "expires_at": expires_at.isoformat(),
            "customer": user.name,
            "restaurant": restaurant_name,
            "items": items,
            "total_amount": total_amount,
            "budget": user.budget,
            "budget_exceeded": total_amount > user.budget,
            "extra_confirmation_required": total_amount > 2000,
            "status": "AWAITING_CONFIRMATION",
            "currency": "INR"
        }

    finally:
        db.close()


# ==========================================
# TOOL 6: PLACE ORDER
# ==========================================

@mcp.tool()
def place_order(
    confirmation_id: str,
    confirm_high_value: bool = False
) -> dict:

    """
    Place an order using a valid preview confirmation.
    Orders above ₹2000 require additional confirmation.
    """

    db = SessionLocal()

    try:

        user = get_authenticated_user(db)

        confirmation = db.query(OrderConfirmation).filter(
            OrderConfirmation.confirmation_id == confirmation_id,
            OrderConfirmation.user_id == user.id
        ).first()

        if not confirmation:
            raise ValueError("Invalid confirmation ID")

        if confirmation.consumed_at is not None:
            raise ValueError("Confirmation has already been used")

        if confirmation.expires_at < datetime.utcnow():
            raise ValueError("Order confirmation has expired")

        cart = db.query(Cart).filter(
            Cart.id == confirmation.cart_id,
            Cart.user_id == user.id,
            Cart.status == "ACTIVE"
        ).first()

        if not cart:
            raise ValueError("Active cart not found")

        cart_items = db.query(CartItem).filter(
            CartItem.cart_id == cart.id
        ).all()

        if not cart_items:
            raise ValueError("Your cart is empty")

        total_amount = 0
        order_items = []

        for item in cart_items:

            dish = db.query(Dish).filter(
                Dish.id == item.dish_id
            ).first()

            if not dish:
                raise ValueError(f"Dish {item.dish_id} not found")

            restaurant = db.query(Restaurant).filter(
                Restaurant.id == dish.restaurant_id
            ).first()

            if not restaurant or not restaurant.is_open:
                raise ValueError("Restaurant is currently closed")

            validate_diet_and_allergens(user, dish)

            item_total = dish.price * item.quantity
            total_amount += item_total

            order_items.append({
                "dish_id": dish.id,
                "quantity": item.quantity,
                "price": dish.price
            })

        if total_amount > 2000 and not confirm_high_value:
            raise ValueError(
                "Additional confirmation required for orders above ₹2000"
            )

        order = Order(
            user_id=user.id,
            total_amount=total_amount,
            status="PLACED"
        )

        db.add(order)
        db.flush()

        for item in order_items:

            order_item = OrderItem(
                order_id=order.id,
                dish_id=item["dish_id"],
                quantity=item["quantity"],
                price=item["price"]
            )

            db.add(order_item)

        confirmation.consumed_at = datetime.utcnow()

        for item in cart_items:
            db.delete(item)

        db.commit()
        db.refresh(order)

        return {
            "message": "Order placed successfully",
            "order_id": order.id,
            "total_amount": order.total_amount,
            "status": order.status,
            "currency": "INR"
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# ==========================================
# TOOL 7: TRACK ORDER
# ==========================================

@mcp.tool()
def track_order(order_id: int) -> dict:

    """Track an order belonging to the authenticated user."""

    db = SessionLocal()

    try:

        user = get_authenticated_user(db)

        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == user.id
        ).first()

        if not order:
            raise ValueError("Order not found")

        order_items = db.query(OrderItem).filter(
            OrderItem.order_id == order.id
        ).all()

        items = []

        for item in order_items:

            dish = db.query(Dish).filter(
                Dish.id == item.dish_id
            ).first()

            items.append({
                "dish_id": item.dish_id,
                "dish_name": dish.name if dish else "Unknown dish",
                "quantity": item.quantity,
                "price": item.price
            })

        return {
            "order_id": order.id,
            "total_amount": order.total_amount,
            "status": order.status,
            "created_at": (
                order.created_at.isoformat()
                if order.created_at else None
            ),
            "items": items,
            "currency": "INR"
        }

    finally:
        db.close()


# ==========================================
# TOOL 8: CANCEL ORDER
# ==========================================

@mcp.tool()
def cancel_order(order_id: int) -> dict:

    """Cancel an order belonging to the authenticated user."""

    db = SessionLocal()

    try:

        user = get_authenticated_user(db)

        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == user.id
        ).first()

        if not order:
            raise ValueError("Order not found")

        if order.status == "CANCELLED":
            raise ValueError("Order is already cancelled")

        if order.status == "DELIVERED":
            raise ValueError("Delivered orders cannot be cancelled")

        order.status = "CANCELLED"

        db.commit()
        db.refresh(order)

        return {
            "message": "Order cancelled successfully",
            "order_id": order.id,
            "status": order.status
        }

    finally:
        db.close()


# ==========================================
# START MCP SERVER
# IMPORTANT: KEEP THIS AT THE VERY END
# ==========================================

if __name__ == "__main__":

    print("Starting Twiggy Genie MCP Server...")

    print("Registered tools:")
    print("1. search_restaurants")
    print("2. get_menu")
    print("3. add_to_cart")
    print("4. view_cart")
    print("5. preview_order")
    print("6. place_order")
    print("7. track_order")
    print("8. cancel_order")

    mcp.run(
        transport="streamable-http",
        host="127.0.0.1",
        port=8001,
        stateless_http=True,
        json_response=True
    )