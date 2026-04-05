from __future__ import annotations

from typing import Optional, Sequence
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import ChatMessage, ChatSession, utc_now


async def create_chat_session(session: AsyncSession) -> ChatSession:
    chat_session = ChatSession(id=uuid4().hex)
    session.add(chat_session)
    await session.commit()
    await session.refresh(chat_session)
    return chat_session


async def get_chat_session(
    session: AsyncSession, chat_session_id: str
) -> Optional[ChatSession]:
    return await session.get(ChatSession, chat_session_id)


async def list_chat_messages(
    session: AsyncSession, chat_session_id: str
) -> Sequence[ChatMessage]:
    result = await session.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == chat_session_id)
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
    )
    return result.scalars().all()


async def create_chat_message(
    session: AsyncSession,
    *,
    chat_session_id: str,
    role: str,
    content: str,
) -> ChatMessage:
    chat_session = await get_chat_session(session, chat_session_id)
    if chat_session is None:
        raise ValueError(f"Chat session '{chat_session_id}' does not exist")

    message = ChatMessage(session_id=chat_session_id, role=role, content=content)
    chat_session.updated_at = utc_now()
    session.add(chat_session)
    session.add(message)
    await session.commit()
    await session.refresh(message)
    return message
