import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    User,
    Cart,
    CartItem,
    Dish,
    Restaurant,
    OrderConfirmation
)
from app.routers.auth import get_current_user
from pydantic import BaseModel

from app.models.entities import (
    User,
    Cart,
    CartItem,
    Dish,
    Restaurant,
    Order,
    OrderItem,
    OrderConfirmation
)


router = APIRouter(prefix="/api/orders", tags=["Orders"])

class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    confirm_high_value: bool = False


@router.post("/preview")
def preview_order(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    # 1. Find the user's active cart
    cart = db.query(Cart).filter(
        Cart.user_id == user.id,
        Cart.status == "ACTIVE"
    ).first()

    if not cart:
        raise HTTPException(400, "Your cart is empty")

    # 2. Get cart items
    cart_items = db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).all()

    if not cart_items:
        raise HTTPException(400, "Your cart is empty")

    total = 0
    items = []

    # 3. Calculate the order total
    for item in cart_items:

        dish = db.query(Dish).filter(
            Dish.id == item.dish_id
        ).first()

        if not dish:
            raise HTTPException(404, "Dish not found")

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        if not restaurant or not restaurant.is_open:
            raise HTTPException(
                400,
                "Restaurant is closed. Cannot place order."
            )

        subtotal = round(dish.price * item.quantity, 2)
        total += subtotal

        items.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": item.quantity,
            "unit_price": dish.price,
            "subtotal": subtotal
        })

    total = round(total, 2)

    # 4. Check user's budget
    budget_exceeded = total > user.budget

    # 5. Additional confirmation for orders above ₹2,000
    extra_confirmation_required = total > 2000

    # 6. Generate confirmation ID
    confirmation_id = str(uuid.uuid4())

    confirmation = OrderConfirmation(
        confirmation_id=confirmation_id,
        user_id=user.id,
        cart_id=cart.id,
        expires_at=datetime.utcnow() + timedelta(minutes=5)
    )

    db.add(confirmation)
    db.commit()

    # 7. Return order preview
    return {
        "message": "Order preview generated successfully",
        "confirmation_id": confirmation_id,
        "expires_in_minutes": 5,
        "customer": {
            "user_id": user.id,
            "city": user.city
        },
        "items": items,
        "total_amount": total,
        "budget": user.budget,
        "budget_exceeded": budget_exceeded,
        "extra_confirmation_required": extra_confirmation_required,
        "status": "AWAITING_CONFIRMATION"
    }

@router.post("/place")
def place_order(
    request: PlaceOrderRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    # 1. Find confirmation
    confirmation = db.query(OrderConfirmation).filter(
        OrderConfirmation.confirmation_id == request.confirmation_id,
        OrderConfirmation.user_id == user.id
    ).first()

    if not confirmation:
        raise HTTPException(404, "Invalid confirmation ID")

    # 2. Check whether already used
    if confirmation.consumed_at is not None:
        raise HTTPException(400, "Confirmation already used")

    # 3. Check expiry
    if confirmation.expires_at < datetime.utcnow():
        raise HTTPException(400, "Order preview has expired")

    # 4. Retrieve the confirmed cart
    cart = db.query(Cart).filter(
        Cart.id == confirmation.cart_id,
        Cart.user_id == user.id,
        Cart.status == "ACTIVE"
    ).first()

    if not cart:
        raise HTTPException(400, "Active cart not found")

    cart_items = db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).all()

    if not cart_items:
        raise HTTPException(400, "Your cart is empty")

    # 5. Recalculate total and validate restaurant status
    total = 0
    order_items_data = []

    for item in cart_items:
        dish = db.query(Dish).filter(
            Dish.id == item.dish_id
        ).first()

        if not dish:
            raise HTTPException(404, "Dish not found")

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        if not restaurant or not restaurant.is_open:
            raise HTTPException(400, "Restaurant is closed")

        # Recheck dietary restrictions
        if user.diet == "veg" and dish.veg_type != "veg":
            raise HTTPException(400, "Vegetarian restriction violated")

        if user.diet == "eggetarian" and dish.veg_type == "nonveg":
            raise HTTPException(400, "Eggetarian restriction violated")

        if user.diet == "jain" and not dish.jain_friendly:
            raise HTTPException(400, "Jain restriction violated")

        # Recheck allergens
        def normalize_allergen(value):
            value = value.lower().strip().replace("-", "_").replace(" ", "_")
            aliases = {
                "peanuts": "peanut",
                "tree_nuts": "tree_nut"
            }
            return aliases.get(value, value)

        user_allergens = {
            normalize_allergen(x) for x in (user.allergens or [])
        }

        dish_allergens = {
            normalize_allergen(x) for x in (dish.allergens or [])
        }

        if user_allergens.intersection(dish_allergens):
            raise HTTPException(400, "Allergen restriction violated")

        subtotal = dish.price * item.quantity
        total += subtotal

        order_items_data.append({
            "dish_id": dish.id,
            "quantity": item.quantity,
            "price": dish.price
        })

    # 6. Check high-value confirmation
    if total > 2000 and not request.confirm_high_value:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Additional confirmation required",
                "total_amount": total,
                "confirmation_required": True
            }
        )

    # 7. Create order
    new_order = Order(
        user_id=user.id,
        total_amount=total,
        status="PLACED"
    )

    db.add(new_order)
    db.flush()

    # 8. Save order items
    for item in order_items_data:
        order_item = OrderItem(
            order_id=new_order.id,
            dish_id=item["dish_id"],
            quantity=item["quantity"],
            price=item["price"]
        )
        db.add(order_item)

    # 9. Consume confirmation
    confirmation.consumed_at = datetime.utcnow()

    # 10. Clear cart items for the next order
    for item in cart_items:
        db.delete(item)

    db.commit()
    db.refresh(new_order)

    return {
        "message": "Order placed successfully",
        "order_id": new_order.id,
        "total_amount": new_order.total_amount,
        "status": new_order.status
    }

@router.get("/{order_id}")
def track_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    # Find order belonging to the logged-in user
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

    # Get ordered items
    items = db.query(OrderItem).filter(
        OrderItem.order_id == order.id
    ).all()

    result = []

    for item in items:
        dish = db.query(Dish).filter(
            Dish.id == item.dish_id
        ).first()

        result.append({
            "dish_id": item.dish_id,
            "dish_name": dish.name if dish else "Unknown dish",
            "quantity": item.quantity,
            "price": item.price
        })

    return {
        "order_id": order.id,
        "total_amount": order.total_amount,
        "status": order.status,
        "created_at": order.created_at,
        "items": result
    }

@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    # 1. Find the order belonging to this user
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

    # 2. Check current order status
    if order.status == "CANCELLED":
        raise HTTPException(400, "Order is already cancelled")

    if order.status == "DELIVERED":
        raise HTTPException(
            400,
            "Delivered orders cannot be cancelled"
        )

    # 3. Update order status
    order.status = "CANCELLED"

    db.commit()
    db.refresh(order)

    return {
        "message": "Order cancelled successfully",
        "order_id": order.id,
        "status": order.status
    }