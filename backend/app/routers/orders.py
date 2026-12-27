import hashlib
import json
import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    Cart, CartItem, Dish, Order, OrderConfirmation,
    OrderItem, Restaurant, User,
)
from app.routers.auth import get_current_user

router = APIRouter(prefix="/api/orders", tags=["Orders"])


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=1)
    confirm_high_value: bool = False


def _normalize_allergen(value: str) -> str:
    value = value.lower().strip().replace("-", "_").replace(" ", "_")
    return {"peanuts": "peanut", "tree_nuts": "tree_nut"}.get(value, value)


def _validate_dish(user: User, dish: Dish):
    diet = (user.diet or "").lower()
    veg_type = (dish.veg_type or "").lower()

    if diet == "veg" and veg_type != "veg":
        raise HTTPException(400, "Vegetarian restriction violated")

    if diet == "eggetarian" and veg_type == "nonveg":
        raise HTTPException(400, "Eggetarian restriction violated")

    if diet == "jain" and not dish.jain_friendly:
        raise HTTPException(400, "Jain restriction violated")

    user_allergens = {
        _normalize_allergen(x) for x in (user.allergens or [])
    }
    dish_allergens = {
        _normalize_allergen(x) for x in (dish.allergens or [])
    }

    matched = sorted(user_allergens.intersection(dish_allergens))

    if matched:
        raise HTTPException(400, detail={
            "message": "Allergen restriction violated",
            "matched_allergens": matched,
        })


def _cart_snapshot(cart_items, db):
    snapshot = []

    for item in sorted(cart_items, key=lambda row: row.dish_id):
        dish = db.query(Dish).filter(Dish.id == item.dish_id).first()

        if not dish:
            raise HTTPException(404, f"Dish {item.dish_id} not found")

        snapshot.append({
            "dish_id": dish.id,
            "restaurant_id": dish.restaurant_id,
            "quantity": item.quantity,
            "unit_price": dish.price,
        })

    payload = json.dumps(
        snapshot, sort_keys=True, separators=(",", ":")
    )

    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _load_validated_cart(db, user, cart, cart_items):
    if not cart_items:
        raise HTTPException(400, "Your cart is empty")

    items = []
    total = 0
    restaurant_id = None
    restaurant_name = None

    for cart_item in cart_items:
        dish = db.query(Dish).filter(
            Dish.id == cart_item.dish_id
        ).first()

        if not dish:
            raise HTTPException(404, f"Dish {cart_item.dish_id} not found")

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        if not restaurant or not restaurant.is_open:
            raise HTTPException(
                400, "Restaurant is closed. Cannot place order."
            )

        if restaurant_id is None:
            restaurant_id = restaurant.id
            restaurant_name = restaurant.name
        elif restaurant_id != restaurant.id:
            raise HTTPException(
                400, "Cart cannot contain items from multiple restaurants"
            )

        _validate_dish(user, dish)

        subtotal = dish.price * cart_item.quantity
        total += subtotal

        items.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": cart_item.quantity,
            "unit_price": dish.price,
            "subtotal": subtotal,
        })

    return items, round(total, 2), restaurant_name


# NEW: List all orders belonging to the logged-in user.
@router.get("/")
def list_orders(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    orders = (
        db.query(Order)
        .filter(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
        .all()
    )

    results = []

    for order in orders:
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
                "price": item.price,
            })

        results.append({
            "order_id": order.id,
            "total_amount": order.total_amount,
            "status": order.status,
            "created_at": order.created_at,
            "items": items,
        })

    return {
        "count": len(results),
        "orders": results,
    }


@router.post("/preview")
def preview_order(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cart = db.query(Cart).filter(
        Cart.user_id == user.id,
        Cart.status == "ACTIVE"
    ).first()

    if not cart:
        raise HTTPException(400, "Your cart is empty")

    cart_items = db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).all()

    items, total, restaurant_name = _load_validated_cart(
        db, user, cart, cart_items
    )

    confirmation_id = str(uuid.uuid4())
    expires_at = datetime.utcnow() + timedelta(minutes=5)

    confirmation = OrderConfirmation(
        confirmation_id=confirmation_id,
        user_id=user.id,
        cart_id=cart.id,
        cart_snapshot_hash=_cart_snapshot(cart_items, db),
        expires_at=expires_at,
    )

    db.add(confirmation)
    db.commit()

    return {
        "message": "Order preview generated successfully",
        "confirmation_id": confirmation_id,
        "expires_at": expires_at.isoformat(),
        "expires_in_minutes": 5,
        "customer": {
            "user_id": user.id,
            "name": user.name,
            "city": user.city,
        },
        "restaurant": restaurant_name,
        "items": items,
        "total_amount": total,
        "budget": user.budget,
        "budget_exceeded": total > (user.budget or 0),
        "extra_confirmation_required": total > 2000,
        "status": "AWAITING_CONFIRMATION",
        "currency": "INR",
    }


@router.post("/place")
def place_order(
    request: PlaceOrderRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    confirmation = db.query(OrderConfirmation).filter(
        OrderConfirmation.confirmation_id == request.confirmation_id,
        OrderConfirmation.user_id == user.id,
    ).first()

    if not confirmation:
        raise HTTPException(404, "Invalid confirmation ID")

    if confirmation.consumed_at is not None:
        raise HTTPException(400, "Confirmation already used")

    expires_at = confirmation.expires_at
    now = (
        datetime.now(expires_at.tzinfo)
        if expires_at.tzinfo
        else datetime.utcnow()
    )

    if expires_at <= now:
        raise HTTPException(400, "Order preview has expired")

    cart = db.query(Cart).filter(
        Cart.id == confirmation.cart_id,
        Cart.user_id == user.id,
        Cart.status == "ACTIVE",
    ).first()

    if not cart:
        raise HTTPException(400, "Active cart not found")

    cart_items = db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).all()

    if not cart_items:
        raise HTTPException(400, "Your cart is empty")

    current_snapshot = _cart_snapshot(cart_items, db)

    if (
        not confirmation.cart_snapshot_hash
        or current_snapshot != confirmation.cart_snapshot_hash
    ):
        raise HTTPException(
            400,
            "Your cart has changed since preview. Please preview your order again."
        )

    items, total, _ = _load_validated_cart(
        db, user, cart, cart_items
    )

    if total > 2000 and not request.confirm_high_value:
        raise HTTPException(400, detail={
            "message": "Additional confirmation required for orders above ₹2,000",
            "total_amount": total,
            "confirmation_required": True,
        })

    try:
        order = Order(
            user_id=user.id,
            total_amount=total,
            status="PLACED"
        )

        db.add(order)
        db.flush()

        for item in items:
            db.add(OrderItem(
                order_id=order.id,
                dish_id=item["dish_id"],
                quantity=item["quantity"],
                price=item["unit_price"],
            ))

        confirmation.consumed_at = datetime.utcnow()

        for cart_item in cart_items:
            db.delete(cart_item)

        db.commit()
        db.refresh(order)

        return {
            "message": "Order placed successfully",
            "order_id": order.id,
            "total_amount": order.total_amount,
            "status": order.status,
            "currency": "INR",
        }

    except Exception:
        db.rollback()
        raise


@router.get("/{order_id}")
def track_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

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
            "price": item.price,
        })

    return {
        "order_id": order.id,
        "total_amount": order.total_amount,
        "status": order.status,
        "created_at": order.created_at,
        "items": items,
    }


@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

    if order.status == "CANCELLED":
        raise HTTPException(400, "Order is already cancelled")

    if order.status == "DELIVERED":
        raise HTTPException(400, "Delivered orders cannot be cancelled")

    order.status = "CANCELLED"

    db.commit()
    db.refresh(order)

    return {
        "message": "Order cancelled successfully",
        "order_id": order.id,
        "status": order.status,
    }