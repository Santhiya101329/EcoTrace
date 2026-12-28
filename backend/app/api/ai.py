"""Gemini AI Chatbot + Voice Assistant API endpoints.
SECURITY: Backend-only GEMINI_API_KEY, rate limited, strictly role-scoped read context.
"""
from typing import Optional
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_optional
from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import rate_limiter
from app.models.entities import User
from app.schemas.operations import AiChatRequest, AiChatResponse, AiVoiceQueryRequest
from app.services.gemini_service import generate_ai_reply, get_ai_health

router = APIRouter(prefix="/ai", tags=["AI Assistant"])


@router.get("/health")
def ai_health():
    return get_ai_health()


@router.post("/chat", response_model=AiChatResponse)
async def ai_chat(
    payload: AiChatRequest,
    request: Request,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"ai:{current_user.id if current_user else client_ip}"
    rate_limiter.check(rate_key, max_requests=settings.ai_rate_limit_per_minute, window_seconds=60)

    result = await generate_ai_reply(
        db,
        message=payload.message,
        user=current_user,
        language=payload.language,
        history=payload.history,
    )
    return AiChatResponse(**result)


@router.post("/voice-query", response_model=AiChatResponse)
async def ai_voice_query(
    payload: AiVoiceQueryRequest,
    request: Request,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"ai_voice:{current_user.id if current_user else client_ip}"
    rate_limiter.check(rate_key, max_requests=settings.ai_rate_limit_per_minute, window_seconds=60)

    result = await generate_ai_reply(
        db,
        message=payload.transcript,
        user=current_user,
        language=payload.language,
        history=payload.history,
    )
    return AiChatResponse(**result)
