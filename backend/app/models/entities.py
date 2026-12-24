from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    ForeignKey,
    DateTime,
    JSON,
    UniqueConstraint
)

from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


# USER TABLE
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(100))
    email = Column(String(150), unique=True, index=True)
    password_hash = Column(String(255))

    address = Column(String(255))
    city = Column(String(50))

    diet = Column(String(20))
    allergens = Column(JSON, default=list)
    budget = Column(Integer, default=500)

    created_at = Column(DateTime(timezone=True), server_default=func.now())


# RESTAURANT TABLE
class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String(10), primary_key=True)

    name = Column(String(150))
    city = Column(String(50))
    cuisine = Column(String(100))
    description = Column(String)

    lat = Column(Float)
    lng = Column(Float)

    rating = Column(Float)
    open_hours = Column(String(50))
    is_open = Column(Boolean)

    price_band = Column(Integer)


# DISH TABLE
class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String(10), primary_key=True)

    restaurant_id = Column(
        String(10),
        ForeignKey("restaurants.id"),
        index=True
    )

    name = Column(String(150))
    veg_type = Column(String(20))
    jain_friendly = Column(Boolean)

    spice_level = Column(Integer)
    allergens = Column(JSON, default=list)

    price = Column(Integer)
    prep_minutes = Column(Integer)
    rating = Column(Float)


# CART TABLE
class Cart(Base):
    __tablename__ = "carts"

    id = Column(Integer, primary_key=True)

    user_id = Column(Integer, ForeignKey("users.id"), unique=True)

    status = Column(String(20), default="ACTIVE")


# CART ITEMS TABLE
class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(Integer, primary_key=True)

    cart_id = Column(Integer, ForeignKey("carts.id"))
    dish_id = Column(String(10), ForeignKey("dishes.id"))

    quantity = Column(Integer, default=1)

    __table_args__ = (
        UniqueConstraint("cart_id", "dish_id"),
    )


# ORDER TABLE
class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True)

    user_id = Column(Integer, ForeignKey("users.id"))

    total_amount = Column(Float)
    status = Column(String(30), default="PLACED")

    created_at = Column(DateTime(timezone=True), server_default=func.now())


# ORDER ITEMS TABLE
class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True)

    order_id = Column(Integer, ForeignKey("orders.id"))
    dish_id = Column(String(10), ForeignKey("dishes.id"))

    quantity = Column(Integer)
    price = Column(Float)


# ORDER CONFIRMATION TABLE
# ORDER CONFIRMATION TABLE
class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id = Column(Integer, primary_key=True)

    confirmation_id = Column(
        String(100),
        unique=True,
        index=True
    )

    user_id = Column(Integer, ForeignKey("users.id"))
    cart_id = Column(Integer, ForeignKey("carts.id"))

    # Snapshot of cart contents at preview time
    cart_snapshot_hash = Column(String(64), nullable=True)

    expires_at = Column(DateTime(timezone=True))
    consumed_at = Column(DateTime(timezone=True), nullable=True)
    cart_snapshot_hash = Column(String(64), nullable=True)

# AUTH TOKEN TABLE
class AuthToken(Base):
    __tablename__ = "auth_tokens"

    id = Column(Integer, primary_key=True, index=True)

    token_hash = Column(String(64), unique=True, index=True, nullable=False)

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())