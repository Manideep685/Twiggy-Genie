from fastapi import FastAPI
from app.database import engine, Base
from app.models import entities
from app.routers import restaurants
from app.routers import menus
from app.routers import carts
from app.routers import auth
from app.routers import orders


Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering platform",
    version="1.0.0"
)

app.include_router(restaurants.router)
app.include_router(menus.router)
app.include_router(carts.router)
app.include_router(auth.router)
app.include_router(orders.router)


@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie!",
        "status": "Running"
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }