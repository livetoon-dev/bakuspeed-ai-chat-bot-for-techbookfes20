from __future__ import annotations

from fastapi import APIRouter, status

from app.core.db import session_context
from app.schemas.chat import ChatSessionResponse
from app.services.chat_sessions import create_chat_session


router = APIRouter(tags=["chat"])


@router.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@router.post(
    "/chat-session",
    response_model=ChatSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_chat_session_route() -> ChatSessionResponse:
    async with session_context() as session:
        chat_session = await create_chat_session(session)

    return ChatSessionResponse(chat_session_id=chat_session.id)
