from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import Restaurant, Dish

router = APIRouter(
    prefix="/api/restaurants",
    tags=["Restaurants"]
)


@router.get("/")
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = Query(default=None, ge=0, le=5),
    veg_only: bool = False,
    max_dish_price: float | None = Query(default=None, ge=0),
    only_open: bool = False,
    db: Session = Depends(get_db)
):
    query = db.query(Restaurant)

    if city:
        query = query.filter(Restaurant.city.ilike(f"%{city}%"))

    if cuisine:
        query = query.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))

    if min_rating is not None:
        query = query.filter(Restaurant.rating >= min_rating)

    if only_open:
        query = query.filter(Restaurant.is_open == True)

    if veg_only or max_dish_price is not None:
        query = query.join(Dish)

        if veg_only:
            query = query.filter(Dish.veg_type == "veg")

        if max_dish_price is not None:
            query = query.filter(Dish.price <= max_dish_price)

        query = query.distinct()

    restaurants = query.all()

    return {
        "count": len(restaurants),
        "restaurants": [
            {
                "id": r.id,
                "name": r.name,
                "city": r.city,
                "cuisine": r.cuisine,
                "rating": r.rating,
                "is_open": r.is_open,
                "price_band": r.price_band
            }
            for r in restaurants
        ]
    }