from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user, get_db
from app.modules.ai_assistant import llm, service
from app.modules.ai_assistant.schemas import ChatRequest
from app.modules.users.models import User

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/status")
def status(_: User = Depends(get_current_user)):
    provider = llm.get_provider()
    return {"assistant_name": service.ASSISTANT_NAME, "demo_mode": provider is None, "provider": provider.name if provider else "demo",
            "model": settings.AI_MODEL if provider else None}


@router.post("/chat")
def chat(data: ChatRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.chat(db, user, data)


@router.get("/conversations")
def conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [{"id": c.id, "title": c.title, "created_at": c.created_at} for c in service.list_conversations(db, user)]


@router.get("/conversations/{conversation_id}")
def conversation(conversation_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.conversation_detail(db, user, conversation_id)


@router.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    service.delete_conversation(db, user, conversation_id)
    return {"ok": True}
