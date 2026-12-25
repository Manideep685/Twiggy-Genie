from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from app.models.entities import User
from app.routers.auth import get_current_user, security
from app.agent import chat_with_agent

router = APIRouter(prefix="/api/chat", tags=["AI Chat"])

# In-memory sessions are suitable for this single-process demo. A production,
# multi-worker deployment should move conversation state to Redis or a database.
_conversations: dict[tuple[int, str], list] = {}

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = None

@router.post("")
async def chat(
    request: ChatRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    user: User = Depends(get_current_user),
):
    session_id = request.session_id or str(uuid4())
    key = (user.id, session_id)
    history = _conversations.get(key, [])
    try:
        answer, updated_history = await chat_with_agent(
            credentials.credentials, request.message, history
        )
        _conversations[key] = updated_history
        return {"session_id": session_id, "reply": answer}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI chat failed: {str(exc)[:300]}")
