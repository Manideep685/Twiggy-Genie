from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import User, Restaurant, Dish, Cart, CartItem
from app.routers.auth import get_current_user

router = APIRouter(
    prefix="/api/cart",
    tags=["Cart"]
)


def get_active_cart(db: Session, user: User):
    return db.query(Cart).filter(
        Cart.user_id == user.id,
        Cart.status == "ACTIVE"
    ).first()


@router.post("/add")
def add_to_cart(
    dish_id: str,
    quantity: int = 1,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    if quantity < 1:
        raise HTTPException(400, "Quantity must be at least 1")

    dish = db.query(Dish).filter(Dish.id == dish_id).first()

    if not dish:
        raise HTTPException(404, "Dish not found")

    # Dietary restrictions
    if user.diet == "veg" and dish.veg_type != "veg":
        raise HTTPException(400, "This dish does not meet your vegetarian preference")

    if user.diet == "eggetarian" and dish.veg_type == "nonveg":
        raise HTTPException(400, "Non-vegetarian dishes are not allowed for eggetarian users")

    if user.diet == "jain" and not dish.jain_friendly:
        raise HTTPException(400, "This dish is not Jain-friendly")

    # Allergen protection
    def normalize(value):
        value = value.lower().strip()
        return value.rstrip("s")

    user_allergens = {
        normalize(a) for a in (user.allergens or [])
    }

    dish_allergens = {
        normalize(a) for a in (dish.allergens or [])
    }

    matched = user_allergens.intersection(dish_allergens)

    if matched:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Dish contains allergens from your profile",
                "matched_allergens": list(matched)
            }
        )

    # Restaurant availability
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == dish.restaurant_id
    ).first()

    if not restaurant or not restaurant.is_open:
        raise HTTPException(400, "Restaurant is closed")

    # Get or create active cart
    cart = get_active_cart(db, user)

    if not cart:
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.commit()
        db.refresh(cart)

    # One restaurant per cart
    existing_items = db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).all()

    if existing_items:
        first_dish = db.query(Dish).filter(
            Dish.id == existing_items[0].dish_id
        ).first()

        if first_dish and first_dish.restaurant_id != dish.restaurant_id:
            raise HTTPException(
                400,
                "You can only order from one restaurant at a time"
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

    return {
        "message": "Item added successfully",
        "dish": dish.name,
        "quantity": item.quantity
    }


# View cart
@router.get("/")
def view_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    cart = get_active_cart(db, user)

    if not cart:
        return {"items": [], "total": 0}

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
            "price": dish.price,
            "subtotal": subtotal
        })

    return {
        "user_id": user.id,
        "items": result,
        "total": total
    }


# Remove individual dish
@router.delete("/{dish_id}")
def remove_from_cart(
    dish_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    cart = get_active_cart(db, user)

    if not cart:
        raise HTTPException(404, "Active cart not found")

    item = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.dish_id == dish_id
    ).first()

    if not item:
        raise HTTPException(404, "Item not found in cart")

    db.delete(item)
    db.commit()

    return {
        "message": "Item removed successfully",
        "dish_id": dish_id
    }


# Clear entire cart
@router.delete("/clear")
def clear_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    cart = get_active_cart(db, user)

    if not cart:
        return {
            "message": "Cart is already empty"
        }

    db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).delete(synchronize_session=False)

    db.commit()

    return {
        "message": "Cart cleared successfully"
    }