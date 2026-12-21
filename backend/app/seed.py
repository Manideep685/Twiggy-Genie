import csv
from pathlib import Path

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.entities import Restaurant, Dish


# Dataset location
BASE_DIR = Path(__file__).resolve().parents[2]
DATASET_DIR = BASE_DIR / "dataset" / "twiggy_genie_v1"


def parse_bool(value):
    return str(value).strip().lower() == "true"


def parse_allergens(value):
    if not value:
        return []

    return [
        item.strip().lower()
        for item in value.split(";")
        if item.strip()
    ]


def seed_restaurants(db: Session):

    file_path = DATASET_DIR / "restaurants.csv"

    with open(file_path, "r", encoding="utf-8-sig", newline="") as file:

        reader = csv.DictReader(file)

        for row in reader:

            restaurant = db.get(Restaurant, row["id"])

            if restaurant is None:
                restaurant = Restaurant(id=row["id"])
                db.add(restaurant)

            restaurant.name = row["name"]
            restaurant.city = row["city"]
            restaurant.cuisine = row["cuisine"]
            restaurant.description = row["description"]
            restaurant.lat = float(row["lat"])
            restaurant.lng = float(row["lng"])
            restaurant.rating = float(row["rating"])
            restaurant.open_hours = row["open_hours"]
            restaurant.is_open = parse_bool(row["is_open"])
            restaurant.price_band = int(row["price_band"])

    db.flush()

    print("Restaurants imported successfully!")


def seed_dishes(db: Session):

    file_path = DATASET_DIR / "dishes.csv"

    with open(file_path, "r", encoding="utf-8-sig", newline="") as file:

        reader = csv.DictReader(file)

        for row in reader:

            dish = db.get(Dish, row["id"])

            if dish is None:
                dish = Dish(id=row["id"])
                db.add(dish)

            dish.restaurant_id = row["restaurant_id"]
            dish.name = row["name"]
            dish.veg_type = row["veg_type"]
            dish.jain_friendly = parse_bool(row["jain_friendly"])
            dish.spice_level = int(row["spice_level"])
            dish.allergens = parse_allergens(row["allergens"])
            dish.price = int(row["price"])
            dish.prep_minutes = int(row["prep_minutes"])
            dish.rating = float(row["rating"])

    db.flush()

    print("Dishes imported successfully!")


def main():

    db = SessionLocal()

    try:

        seed_restaurants(db)
        seed_dishes(db)

        db.commit()

        restaurant_count = db.query(Restaurant).count()
        dish_count = db.query(Dish).count()

        print("\n========== DATABASE SUMMARY ==========")
        print(f"Restaurants: {restaurant_count}")
        print(f"Dishes: {dish_count}")
        print("Dataset import completed!")
        print("======================================")

    except Exception as error:

        db.rollback()
        print("Dataset import failed:", error)
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()