from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import User, Restaurant, Dish, Cart, CartItem
from app.routers.auth import get_current_user

router = APIRouter(
    prefix="/api/cart",
    tags=["Cart"]
)


# ADD ITEM TO CART
@router.post("/add")
def add_to_cart(
    dish_id: str,
    quantity: int = 1,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if quantity < 1:
        raise HTTPException(400, "Quantity must be at least 1")

    dish = db.query(Dish).filter(
        Dish.id == dish_id
    ).first()

    if not dish:
        raise HTTPException(404, "Dish not found")

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == dish.restaurant_id
    ).first()

    if not restaurant or not restaurant.is_open:
        raise HTTPException(400, "Restaurant is currently closed")

    # Find or create the user's active cart
    cart = db.query(Cart).filter(
        Cart.user_id == current_user.id,
        Cart.status == "ACTIVE"
    ).first()

    if not cart:
        cart = Cart(user_id=current_user.id, status="ACTIVE")
        db.add(cart)
        db.commit()
        db.refresh(cart)

    # Prevent mixing dishes from different restaurants
    existing_items = db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).all()

    if existing_items:
        existing_dish = db.query(Dish).filter(
            Dish.id == existing_items[0].dish_id
        ).first()

        if existing_dish.restaurant_id != dish.restaurant_id:
            raise HTTPException(
                400,
                "Your cart contains items from another restaurant. Clear it first."
            )

    # Add or update item
    item = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.dish_id == dish_id
    ).first()

    if item:
        item.quantity += quantity
    else:
        item = CartItem(
            cart_id=cart.id,
            dish_id=dish_id,
            quantity=quantity
        )
        db.add(item)

    db.commit()
    db.refresh(item)

    return {
        "message": "Item added to cart successfully",
        "user_id": current_user.id,
        "dish": dish.name,
        "quantity": item.quantity
    }


# VIEW USER'S CART
@router.get("/")
def view_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    cart = db.query(Cart).filter(
        Cart.user_id == current_user.id,
        Cart.status == "ACTIVE"
    ).first()

    if not cart:
        return {
            "user_id": current_user.id,
            "items": [],
            "total": 0
        }

    items = db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).all()

    result = []
    total = 0

    for item in items:
        dish = db.query(Dish).filter(
            Dish.id == item.dish_id
        ).first()

        if not dish:
            continue

        subtotal = dish.price * item.quantity
        total += subtotal

        result.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": item.quantity,
            "unit_price": dish.price,
            "subtotal": subtotal
        })

    return {
        "user_id": current_user.id,
        "items": result,
        "total": total
    }