import hashlib
import json
import os
import re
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
    OrderConfirmation,
)


RESOURCE_URL = (
    os.getenv("MCP_PUBLIC_URL")
    or f"{os.getenv('RENDER_EXTERNAL_URL', 'http://127.0.0.1:8001')}/mcp"
)


HIGH_VALUE_LIMIT = 2000
MAX_CART_QUANTITY = 20


# ---------------------------------------------------------
# AUTHENTICATION
# ---------------------------------------------------------

class DatabaseTokenVerifier(TokenVerifier):

    async def verify_token(self, token: str) -> AccessToken | None:
        db = SessionLocal()

        try:
            token_hash = hashlib.sha256(token.encode()).hexdigest()

            auth_token = (
                db.query(AuthToken)
                .filter(AuthToken.token_hash == token_hash)
                .first()
            )

            if not auth_token:
                return None

            user = (
                db.query(User)
                .filter(User.id == auth_token.user_id)
                .first()
            )

            if not user:
                return None

            return AccessToken(
                token=token,
                client_id=str(user.id),
                scopes=[],
                resource=RESOURCE_URL,
            )

        finally:
            db.close()


mcp = MCPServer(
    "Twiggy Genie",
    token_verifier=DatabaseTokenVerifier(),
    auth=AuthSettings(
        issuer_url=AnyHttpUrl(RESOURCE_URL),
        resource_server_url=AnyHttpUrl(RESOURCE_URL),
    ),
)


# ---------------------------------------------------------
# AUTHENTICATED USER
# ---------------------------------------------------------

def get_authenticated_user(db):
    access_token = get_access_token()

    if not access_token:
        raise ValueError("Authentication required.")

    user_id = access_token.client_id

    user = (
        db.query(User)
        .filter(User.id == user_id)
        .first()
    )

    if not user:
        raise ValueError("User account not found.")

    return user


# ---------------------------------------------------------
# ALLERGEN NORMALIZATION
# ---------------------------------------------------------

ALLERGEN_ALIASES = {
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree_nuts": "tree_nut",
    "tree nuts": "tree_nut",
    "almonds": "tree_nut",
    "cashews": "tree_nut",
    "walnuts": "tree_nut",
    "milk": "milk",
    "dairy": "milk",
    "lactose": "milk",
    "casein": "milk",
    "whey": "milk",
    "butter": "milk",
    "cheese": "milk",
    "paneer": "milk",
    "cream": "milk",
    "ghee": "milk",
    "curd": "milk",
    "yogurt": "milk",
    "yoghurt": "milk",
    "gluten": "gluten",
    "wheat": "gluten",
    "soybeans": "soy",
    "soya": "soy",
    "soybean": "soy",
    "shellfish": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
}


DISH_ALLERGEN_KEYWORDS = {
    "peanut": [
        "peanut",
        "groundnut",
        "moongphali",
    ],
    "milk": [
        "paneer",
        "cheese",
        "butter",
        "cream",
        "milk",
        "ghee",
        "curd",
        "yogurt",
        "yoghurt",
        "malai",
        "khoa",
        "khoya",
        "rabri",
        "lassi",
    ],
    "tree_nut": [
        "almond",
        "cashew",
        "kaju",
        "walnut",
        "pista",
        "pistachio",
    ],
    "gluten": [
        "wheat",
        "maida",
        "atta",
        "bread",
        "roti",
        "naan",
        "paratha",
    ],
    "soy": [
        "soy",
        "soya",
    ],
    "shellfish": [
        "prawn",
        "shrimp",
        "crab",
        "lobster",
    ],
}


def normalize_allergen(value: str) -> str:
    value = str(value).strip().lower()
    return ALLERGEN_ALIASES.get(value, value)


def get_normalized_allergens(values) -> set:
    if not values:
        return set()

    if isinstance(values, str):
        values = [values]

    return {
        normalize_allergen(value)
        for value in values
        if value
    }


def detect_name_allergens(dish_name: str) -> set:
    """
    Conservative name-based detection.

    The database does not currently contain a complete ingredient
    list. These checks catch obvious allergen indicators in dish names.
    """

    name = str(dish_name).lower()
    detected = set()

    for allergen, keywords in DISH_ALLERGEN_KEYWORDS.items():
        for keyword in keywords:
            pattern = r"(?<![a-z])" + re.escape(keyword) + r"(?![a-z])"

            if re.search(pattern, name):
                detected.add(allergen)
                break

    return detected


# ---------------------------------------------------------
# DIET AND ALLERGEN VALIDATION
# ---------------------------------------------------------

def validate_diet_and_allergens(user, dish):
    diet = str(user.diet or "").strip().lower()
    veg_type = str(dish.veg_type or "").strip().lower()

    if diet == "veg":
        if veg_type != "veg":
            return False, "This dish is not suitable for your vegetarian diet."

    elif diet == "eggetarian":
        if veg_type == "nonveg":
            return False, "This dish is not suitable for your eggetarian diet."

    elif diet == "jain":
        if not bool(dish.jain_friendly):
            return False, "This dish is not marked as Jain-friendly."

    elif diet == "nonveg":
        pass

    user_allergens = get_normalized_allergens(user.allergens)
    dish_allergens = get_normalized_allergens(dish.allergens)
    name_allergens = detect_name_allergens(dish.name)

    detected_allergens = dish_allergens | name_allergens
    conflicts = user_allergens.intersection(detected_allergens)

    if conflicts:
        names = ", ".join(sorted(conflicts))

        return (
            False,
            f"This dish may contain your restricted allergen(s): {names}. "
            "I cannot add it to your cart.",
        )

    return True, None


def is_dish_allowed(user, dish) -> bool:
    allowed, _ = validate_diet_and_allergens(user, dish)
    return allowed


# ---------------------------------------------------------
# CART HELPERS
# ---------------------------------------------------------

def get_or_create_cart(db, user):
    cart = (
        db.query(Cart)
        .filter(
            Cart.user_id == user.id,
            Cart.status == "active",
        )
        .first()
    )

    if not cart:
        cart = Cart(
            user_id=user.id,
            status="active",
        )

        db.add(cart)
        db.flush()

    return cart


def calculate_cart_total(db, cart):
    total = 0

    items = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id)
        .all()
    )

    for item in items:
        dish = (
            db.query(Dish)
            .filter(Dish.id == item.dish_id)
            .first()
        )

        if dish:
            total += float(dish.price) * item.quantity

    return round(total, 2)


def make_cart_snapshot(db, cart):
    items = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id)
        .all()
    )

    snapshot = []

    for item in items:
        dish = (
            db.query(Dish)
            .filter(Dish.id == item.dish_id)
            .first()
        )

        if dish:
            snapshot.append({
                "dish_id": dish.id,
                "quantity": item.quantity,
                "price": float(dish.price),
            })

    snapshot.sort(key=lambda x: str(x["dish_id"]))
    raw = json.dumps(snapshot, sort_keys=True)

    return hashlib.sha256(raw.encode()).hexdigest()


def validate_restaurant_open(restaurant):
    if not restaurant or not restaurant.is_open:
        return False

    return True


# ---------------------------------------------------------
# RESTAURANT SEARCH
# ---------------------------------------------------------

@mcp.tool()
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = None,
    only_open: bool = True,
    limit: int = 10,
) -> dict:
    """
    Search restaurants using the authenticated user's dietary
    restrictions and allergen preferences.
    """

    db = SessionLocal()

    try:
        user = get_authenticated_user(db)
        query = db.query(Restaurant)

        if city:
            query = query.filter(
                Restaurant.city.ilike(f"%{city}%")
            )

        if cuisine:
            query = query.filter(
                Restaurant.cuisine.ilike(f"%{cuisine}%")
            )

        if min_rating is not None:
            query = query.filter(
                Restaurant.rating >= min_rating
            )

        if only_open:
            query = query.filter(
                Restaurant.is_open.is_(True)
            )

        restaurants = query.limit(min(max(limit, 1), 30)).all()
        results = []

        for restaurant in restaurants:
            dishes = (
                db.query(Dish)
                .filter(Dish.restaurant_id == restaurant.id)
                .all()
            )

            compatible_dishes = [
                dish for dish in dishes
                if is_dish_allowed(user, dish)
                and float(dish.price) <= float(user.budget or 500)
            ]

            if not compatible_dishes:
                continue

            results.append({
                "restaurant_id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "rating": restaurant.rating,
                "is_open": restaurant.is_open,
                "price_band": restaurant.price_band,
                "compatible_dish_count": len(compatible_dishes),
                "lowest_dish_price": min(
                    float(d.price) for d in compatible_dishes
                ),
            })

        return {
            "success": True,
            "restaurants": results,
            "count": len(results),
            "user_diet": user.diet,
        }

    except Exception as exc:
        return {
            "success": False,
            "error": str(exc),
        }

    finally:
        db.close()


# ---------------------------------------------------------
# MENU
# ---------------------------------------------------------

@mcp.tool()
def get_menu(restaurant_id: str) -> dict:
    """
    Return dishes compatible with the authenticated user's
    diet, allergens, and individual dish budget.
    """

    db = SessionLocal()

    try:
        user = get_authenticated_user(db)

        restaurant = (
            db.query(Restaurant)
            .filter(Restaurant.id == restaurant_id)
            .first()
        )

        if not restaurant:
            return {
                "success": False,
                "error": "Restaurant not found.",
            }

        dishes = (
            db.query(Dish)
            .filter(Dish.restaurant_id == restaurant_id)
            .all()
        )

        menu = []

        for dish in dishes:
            if not is_dish_allowed(user, dish):
                continue

            if float(dish.price) > float(user.budget or 500):
                continue

            menu.append({
                "dish_id": dish.id,
                "name": dish.name,
                "price": float(dish.price),
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens,
                "rating": dish.rating,
                "prep_minutes": dish.prep_minutes,
            })

        return {
            "success": True,
            "restaurant": restaurant.name,
            "restaurant_id": restaurant.id,
            "menu": menu,
            "count": len(menu),
        }

    except Exception as exc:
        return {
            "success": False,
            "error": str(exc),
        }

    finally:
        db.close()


# ---------------------------------------------------------
# CHEAPEST DISHES
# ---------------------------------------------------------

@mcp.tool()
def get_cheapest_dishes(restaurant_id: str) -> dict:
    """
    Find the cheapest compatible dishes in a restaurant.
    """

    db = SessionLocal()

    try:
        user = get_authenticated_user(db)

        restaurant = (
            db.query(Restaurant)
            .filter(Restaurant.id == restaurant_id)
            .first()
        )

        if not restaurant:
            return {
                "success": False,
                "error": "Restaurant not found.",
            }

        dishes = (
            db.query(Dish)
            .filter(Dish.restaurant_id == restaurant_id)
            .all()
        )

        compatible = [
            dish for dish in dishes
            if is_dish_allowed(user, dish)
            and float(dish.price) <= float(user.budget or 500)
        ]

        if not compatible:
            return {
                "success": True,
                "restaurant": restaurant.name,
                "dishes": [],
                "message": "No compatible dishes found within your budget.",
            }

        cheapest_price = min(float(d.price) for d in compatible)

        cheapest = [
            {
                "dish_id": dish.id,
                "name": dish.name,
                "price": float(dish.price),
                "veg_type": dish.veg_type,
            }
            for dish in compatible
            if float(dish.price) == cheapest_price
        ]

        return {
            "success": True,
            "restaurant": restaurant.name,
            "dishes": cheapest,
        }

    except Exception as exc:
        return {
            "success": False,
            "error": str(exc),
        }

    finally:
        db.close()


# ---------------------------------------------------------
# ADD TO CART
# ---------------------------------------------------------

@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1) -> dict:
    """
    Add a dish to the authenticated user's cart.

    Enforces diet, allergen, restaurant availability,
    quantity, single-restaurant, and budget restrictions.
    """

    db = SessionLocal()

    try:
        user = get_authenticated_user(db)

        if quantity < 1 or quantity > MAX_CART_QUANTITY:
            return {
                "success": False,
                "error": f"Quantity must be between 1 and {MAX_CART_QUANTITY}.",
            }

        dish = (
            db.query(Dish)
            .filter(Dish.id == dish_id)
            .first()
        )

        if not dish:
            return {
                "success": False,
                "error": "Dish not found.",
            }

        allowed, reason = validate_diet_and_allergens(user, dish)

        if not allowed:
            return {
                "success": False,
                "error": reason,
            }

        restaurant = (
            db.query(Restaurant)
            .filter(Restaurant.id == dish.restaurant_id)
            .first()
        )

        if not validate_restaurant_open(restaurant):
            return {
                "success": False,
                "error": "This restaurant is currently closed.",
            }

        cart = get_or_create_cart(db, user)

        existing_items = (
            db.query(CartItem)
            .filter(CartItem.cart_id == cart.id)
            .all()
        )

        for item in existing_items:
            existing_dish = (
                db.query(Dish)
                .filter(Dish.id == item.dish_id)
                .first()
            )

            if (
                existing_dish
                and existing_dish.restaurant_id != dish.restaurant_id
            ):
                return {
                    "success": False,
                    "error": (
                        "Your cart contains items from another restaurant. "
                        "Please clear your cart before switching restaurants."
                    ),
                }

        cart_item = (
            db.query(CartItem)
            .filter(
                CartItem.cart_id == cart.id,
                CartItem.dish_id == dish.id,
            )
            .first()
        )

        new_quantity = quantity

        if cart_item:
            new_quantity += cart_item.quantity

        if new_quantity > MAX_CART_QUANTITY:
            return {
                "success": False,
                "error": f"Maximum quantity per dish is {MAX_CART_QUANTITY}.",
            }

        current_total = calculate_cart_total(db, cart)

        old_item_total = (
            float(dish.price) * cart_item.quantity
            if cart_item
            else 0
        )

        new_total = (
            current_total
            - old_item_total
            + float(dish.price) * new_quantity
        )

        budget = float(user.budget or 500)

        if new_total > budget:
            return {
                "success": False,
                "error": (
                    f"Adding this dish would make your cart total "
                    f"₹{new_total:.2f}, exceeding your budget of ₹{budget:.2f}. "
                    "I have not added the dish."
                ),
            }

        if cart_item:
            cart_item.quantity = new_quantity

        else:
            cart_item = CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity,
            )

            db.add(cart_item)

        db.commit()

        return {
            "success": True,
            "message": "Dish added to cart.",
            "dish": dish.name,
            "quantity": cart_item.quantity,
            "unit_price": float(dish.price),
            "cart_total": round(new_total, 2),
            "budget": budget,
        }

    except Exception as exc:
        db.rollback()

        return {
            "success": False,
            "error": str(exc),
        }

    finally:
        db.close()


# ---------------------------------------------------------
# VIEW CART
# ---------------------------------------------------------

@mcp.tool()
def view_cart() -> dict:
    """
    View the authenticated user's active cart.
    """

    db = SessionLocal()

    try:
        user = get_authenticated_user(db)

        cart = (
            db.query(Cart)
            .filter(
                Cart.user_id == user.id,
                Cart.status == "active",
            )
            .first()
        )

        if not cart:
            return {
                "success": True,
                "items": [],
                "total": 0,
                "message": "Your cart is empty.",
            }

        items = (
            db.query(CartItem)
            .filter(CartItem.cart_id == cart.id)
            .all()
        )

        result = []
        total = 0

        for item in items:
            dish = (
                db.query(Dish)
                .filter(Dish.id == item.dish_id)
                .first()
            )

            if not dish:
                continue

            subtotal = float(dish.price) * item.quantity
            total += subtotal

            result.append({
                "dish_id": dish.id,
                "name": dish.name,
                "quantity": item.quantity,
                "unit_price": float(dish.price),
                "subtotal": round(subtotal, 2),
            })

        return {
            "success": True,
            "items": result,
            "total": round(total, 2),
            "budget": float(user.budget or 500),
        }

    except Exception as exc:
        return {
            "success": False,
            "error": str(exc),
        }

    finally:
        db.close()


# ---------------------------------------------------------
# PREVIEW ORDER
# ---------------------------------------------------------

@mcp.tool()
def preview_order() -> dict:
    """
    Validate the cart and generate an expiring order confirmation.
    """

    db = SessionLocal()

    try:
        user = get_authenticated_user(db)

        cart = (
            db.query(Cart)
            .filter(
                Cart.user_id == user.id,
                Cart.status == "active",
            )
            .first()
        )

        if not cart:
            return {
                "success": False,
                "error": "Your cart is empty.",
            }

        items = (
            db.query(CartItem)
            .filter(CartItem.cart_id == cart.id)
            .all()
        )

        if not items:
            return {
                "success": False,
                "error": "Your cart is empty.",
            }

        restaurant_id = None

        for item in items:
            dish = (
                db.query(Dish)
                .filter(Dish.id == item.dish_id)
                .first()
            )

            if not dish:
                return {
                    "success": False,
                    "error": "A dish in your cart is no longer available.",
                }

            allowed, reason = validate_diet_and_allergens(user, dish)

            if not allowed:
                return {
                    "success": False,
                    "error": reason,
                }

            if restaurant_id is None:
                restaurant_id = dish.restaurant_id

            elif restaurant_id != dish.restaurant_id:
                return {
                    "success": False,
                    "error": "Your cart contains dishes from different restaurants.",
                }

        restaurant = (
            db.query(Restaurant)
            .filter(Restaurant.id == restaurant_id)
            .first()
        )

        if not validate_restaurant_open(restaurant):
            return {
                "success": False,
                "error": "The restaurant is currently closed.",
            }

        total = calculate_cart_total(db, cart)
        budget = float(user.budget or 500)

        if total > budget:
            return {
                "success": False,
                "error": (
                    f"Cart total ₹{total:.2f} exceeds your budget "
                    f"of ₹{budget:.2f}."
                ),
            }

        confirmation_id = str(uuid.uuid4())

        confirmation = OrderConfirmation(
            confirmation_id=confirmation_id,
            user_id=user.id,
            cart_id=cart.id,
            cart_snapshot_hash=make_cart_snapshot(db, cart),
            expires_at=datetime.utcnow() + timedelta(minutes=5),
        )

        db.add(confirmation)
        db.commit()

        return {
            "success": True,
            "confirmation_id": confirmation_id,
            "restaurant": restaurant.name,
            "total": round(total, 2),
            "budget": budget,
            "expires_in_minutes": 5,
            "extra_confirmation_required": total > HIGH_VALUE_LIMIT,
            "message": (
                "Please review your order and explicitly confirm "
                "before placing it."
            ),
        }

    except Exception as exc:
        db.rollback()

        return {
            "success": False,
            "error": str(exc),
        }

    finally:
        db.close()


# ---------------------------------------------------------
# PLACE ORDER
# ---------------------------------------------------------

@mcp.tool()
def place_order(
    confirmation_id: str,
    user_confirmation: str,
) -> dict:
    """
    Place an order only after a valid preview and explicit confirmation.
    """

    db = SessionLocal()

    try:
        user = get_authenticated_user(db)

        confirmation = (
            db.query(OrderConfirmation)
            .filter(
                OrderConfirmation.confirmation_id == confirmation_id,
                OrderConfirmation.user_id == user.id,
            )
            .first()
        )

        if not confirmation:
            return {
                "success": False,
                "error": "Invalid order confirmation.",
            }

        if confirmation.consumed_at:
            return {
                "success": False,
                "error": "This confirmation has already been used.",
            }

        if confirmation.expires_at < datetime.utcnow():
            return {
                "success": False,
                "error": "Your order preview has expired. Please preview again.",
            }

        if str(user_confirmation).strip().upper() not in {
            "YES",
            "CONFIRM",
            "YES, PLACE ORDER",
            "PLACE ORDER",
        }:
            return {
                "success": False,
                "error": "Explicit confirmation is required to place the order.",
            }

        cart = (
            db.query(Cart)
            .filter(
                Cart.id == confirmation.cart_id,
                Cart.user_id == user.id,
                Cart.status == "active",
            )
            .first()
        )

        if not cart:
            return {
                "success": False,
                "error": "The cart is no longer active.",
            }

        current_snapshot = make_cart_snapshot(db, cart)

        if current_snapshot != confirmation.cart_snapshot_hash:
            return {
                "success": False,
                "error": "Your cart changed after preview. Please preview again.",
            }

        items = (
            db.query(CartItem)
            .filter(CartItem.cart_id == cart.id)
            .all()
        )

        if not items:
            return {
                "success": False,
                "error": "Your cart is empty.",
            }

        total = 0
        order_items = []
        restaurant_id = None

        for item in items:
            dish = (
                db.query(Dish)
                .filter(Dish.id == item.dish_id)
                .first()
            )

            if not dish:
                return {
                    "success": False,
                    "error": "A dish is no longer available.",
                }

            allowed, reason = validate_diet_and_allergens(user, dish)

            if not allowed:
                return {
                    "success": False,
                    "error": reason,
                }

            if restaurant_id is None:
                restaurant_id = dish.restaurant_id

            elif restaurant_id != dish.restaurant_id:
                return {
                    "success": False,
                    "error": "Cart contains dishes from different restaurants.",
                }

            subtotal = float(dish.price) * item.quantity
            total += subtotal

            order_items.append({
                "dish": dish,
                "quantity": item.quantity,
                "price": float(dish.price),
            })

        restaurant = (
            db.query(Restaurant)
            .filter(Restaurant.id == restaurant_id)
            .first()
        )

        if not validate_restaurant_open(restaurant):
            return {
                "success": False,
                "error": "The restaurant is currently closed.",
            }

        budget = float(user.budget or 500)

        if total > budget:
            return {
                "success": False,
                "error": "Order exceeds your budget.",
            }

        if total > HIGH_VALUE_LIMIT:
            if str(user_confirmation).strip().upper() != "YES":
                return {
                    "success": False,
                    "error": (
                        "This order exceeds ₹2,000. "
                        "A separate explicit confirmation is required."
                    ),
                }

        order = Order(
            user_id=user.id,
            total_amount=round(total, 2),
            status="placed",
        )

        db.add(order)
        db.flush()

        for item in order_items:
            db.add(
                OrderItem(
                    order_id=order.id,
                    dish_id=item["dish"].id,
                    quantity=item["quantity"],
                    price=item["price"],
                )
            )

        confirmation.consumed_at = datetime.utcnow()
        cart.status = "ordered"

        db.commit()

        return {
            "success": True,
            "order_id": order.id,
            "total": round(total, 2),
            "status": order.status,
            "message": "Your order has been placed successfully.",
        }

    except Exception as exc:
        db.rollback()

        return {
            "success": False,
            "error": str(exc),
        }

    finally:
        db.close()


# ---------------------------------------------------------
# TRACK ORDER
# ---------------------------------------------------------

@mcp.tool()
def track_order(order_id: str | None = None) -> dict:
    """
    Track a specific order or the user's latest order.
    """

    db = SessionLocal()

    try:
        user = get_authenticated_user(db)

        query = db.query(Order).filter(
            Order.user_id == user.id
        )

        if order_id:
            query = query.filter(Order.id == order_id)

        order = (
            query.order_by(Order.created_at.desc())
            .first()
        )

        if not order:
            return {
                "success": False,
                "error": "No matching order was found.",
            }

        return {
            "success": True,
            "order_id": order.id,
            "status": order.status,
            "total": float(order.total_amount),
            "created_at": (
                order.created_at.isoformat()
                if order.created_at else None
            ),
        }

    except Exception as exc:
        return {
            "success": False,
            "error": str(exc),
        }

    finally:
        db.close()


# ---------------------------------------------------------
# CANCEL ORDER
# ---------------------------------------------------------

@mcp.tool()
def cancel_order(order_id: str) -> dict:
    """
    Cancel an eligible order belonging to the authenticated user.
    The agent must obtain explicit user confirmation first.
    """

    db = SessionLocal()

    try:
        user = get_authenticated_user(db)

        order = (
            db.query(Order)
            .filter(
                Order.id == order_id,
                Order.user_id == user.id,
            )
            .first()
        )

        if not order:
            return {
                "success": False,
                "error": "Order not found.",
            }

        if order.status in {"delivered", "cancelled"}:
            return {
                "success": False,
                "error": (
                    f"This order cannot be cancelled because its status "
                    f"is {order.status}."
                ),
            }

        order.status = "cancelled"
        db.commit()

        return {
            "success": True,
            "order_id": order.id,
            "status": order.status,
            "message": "Order cancelled successfully.",
        }

    except Exception as exc:
        db.rollback()

        return {
            "success": False,
            "error": str(exc),
        }

    finally:
        db.close()


# ---------------------------------------------------------
# START MCP SERVER
# ---------------------------------------------------------

if __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8001")),
        stateless_http=True,
        json_response=True,
    )