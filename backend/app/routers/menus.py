from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import Restaurant, Dish

router = APIRouter(
    prefix="/api/restaurants",
    tags=["Menus"]
)


@router.get("/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    db: Session = Depends(get_db)
):
    # Find the restaurant
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    # Get all dishes for this restaurant
    dishes = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id
    ).all()

    return {
        "restaurant": {
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "is_open": restaurant.is_open
        },
        "total_dishes": len(dishes),
        "menu": [
            {
                "id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens,
                "price": dish.price,
                "prep_minutes": dish.prep_minutes,
                "rating": dish.rating
            }
            for dish in dishes
        ]
    }