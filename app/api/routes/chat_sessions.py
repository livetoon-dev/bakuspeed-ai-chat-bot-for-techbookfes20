from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.core.db import session_context
from app.schemas.chat import ChatMessageCreate, ChatReplyResponse, ChatSessionResponse
from app.services.chat_sessions import (
    create_chat_message,
    create_chat_session,
    get_chat_session,
    list_chat_messages,
)
from app.services.chat_runtime import generate_assistant_response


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


@router.post(
    "/chat-session/{chat_session_id}/message",
    response_model=ChatReplyResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_chat_message_route(
    chat_session_id: str, payload: ChatMessageCreate
) -> ChatReplyResponse:
    content = payload.content.strip()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message content must not be empty.",
        )

    async with session_context() as session:
        chat_session = await get_chat_session(session, chat_session_id)
        if chat_session is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session was not found.",
            )

        await create_chat_message(
            session,
            chat_session_id=chat_session_id,
            role="user",
            content=content,
        )
        messages = await list_chat_messages(session, chat_session_id)

    assistant_response = await generate_assistant_response(
        list(messages), session_id=chat_session_id
    )

    async with session_context() as session:
        assistant_message = await create_chat_message(
            session,
            chat_session_id=chat_session_id,
            role="assistant",
            content=assistant_response.content,
        )

    return ChatReplyResponse(
        content=assistant_message.content,
        created_at=assistant_message.created_at,
        timings=assistant_response.timings,
    )
