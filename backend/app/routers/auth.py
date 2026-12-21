import hashlib
import secrets
import uuid

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import User, AuthToken


router = APIRouter(tags=["Authentication"])

security = HTTPBearer(auto_error=False)


# Request format for evaluation token
class EvalTokenRequest(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: int = Field(default=500, ge=0)


# Hash the token before storing it
def hash_token(token: str):
    return hashlib.sha256(token.encode()).hexdigest()


# Create a fresh evaluation user
@router.post("/api/eval/token")
def create_eval_token(
    request: EvalTokenRequest,
    db: Session = Depends(get_db)
):
    user = User(
        name="Evaluation User",
        email=f"eval_{uuid.uuid4().hex}@twiggy.local",
        diet=request.diet,
        allergens=request.allergens,
        city=request.city,
        budget=request.budget
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    # Generate a secure unique token
    token = secrets.token_urlsafe(32)

    auth_token = AuthToken(
        token_hash=hash_token(token),
        user_id=user.id
    )

    db.add(auth_token)
    db.commit()

    return {
        "access_token": token,
        "token": token,
        "token_type": "bearer",
        "user_id": user.id,
        "profile": {
            "diet": user.diet,
            "allergens": user.allergens,
            "city": user.city,
            "budget": user.budget
        }
    }


# Authenticate incoming API requests
def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    if not credentials:
        raise HTTPException(
            status_code=401,
            detail="Authentication required"
        )

    token_hash = hash_token(credentials.credentials)

    auth_token = db.query(AuthToken).filter(
        AuthToken.token_hash == token_hash
    ).first()

    if not auth_token:
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication token"
        )

    user = db.query(User).filter(
        User.id == auth_token.user_id
    ).first()

    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return user

@router.get("/api/me")
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return {
        "user_id": current_user.id,
        "name": current_user.name,
        "diet": current_user.diet,
        "allergens": current_user.allergens,
        "city": current_user.city,
        "budget": current_user.budget
    }