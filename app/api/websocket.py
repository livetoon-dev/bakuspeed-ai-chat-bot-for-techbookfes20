from __future__ import annotations

import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.core.db import session_context
from app.schemas.chat import (
    AssistantChunkEvent,
    AssistantDoneEvent,
    ChatMessageRead,
    ErrorEvent,
    HistoryEvent,
    UserMessageEvent,
)
from app.services.chat_sessions import (
    create_chat_message,
    get_chat_session,
    list_chat_messages,
)
from app.services.llm import llm_service


router = APIRouter(tags=["chat"])
logger = logging.getLogger(__name__)


async def _send_error(websocket: WebSocket, message: str) -> None:
    await websocket.send_json(ErrorEvent(message=message).model_dump(mode="json"))


@router.websocket("/ws/{chat_session_id}")
async def chat_websocket(websocket: WebSocket, chat_session_id: str) -> None:
    await websocket.accept()

    async with session_context() as session:
        chat_session = await get_chat_session(session, chat_session_id)
        if chat_session is None:
            await _send_error(websocket, "Chat session was not found.")
            await websocket.close(code=4404)
            return

        history = await list_chat_messages(session, chat_session_id)

    await websocket.send_json(
        HistoryEvent(
            messages=[
                ChatMessageRead(
                    role=message.role,
                    content=message.content,
                    created_at=message.created_at,
                )
                for message in history
            ]
        ).model_dump(mode="json")
    )

    while True:
        try:
            payload = await websocket.receive_json()
        except WebSocketDisconnect:
            break
        except Exception:
            await _send_error(websocket, "Failed to read websocket payload.")
            continue

        try:
            event = UserMessageEvent.model_validate(payload)
        except ValidationError:
            await _send_error(websocket, "Unsupported websocket event.")
            continue

        content = event.content.strip()
        if not content:
            await _send_error(websocket, "Message content must not be empty.")
            continue

        async with session_context() as session:
            await create_chat_message(
                session,
                chat_session_id=chat_session_id,
                role="user",
                content=content,
            )
            messages = await list_chat_messages(session, chat_session_id)

        assistant_parts: list[str] = []
        try:
            async for chunk in llm_service.stream_chat_response(messages):
                assistant_parts.append(chunk)
                await websocket.send_json(
                    AssistantChunkEvent(content=chunk).model_dump(mode="json")
                )
        except Exception as exc:
            logger.exception("Assistant response generation failed")
            await _send_error(websocket, f"Assistant response generation failed: {exc}")
            continue

        assistant_content = "".join(assistant_parts).strip()
        if not assistant_content:
            assistant_content = "The assistant returned an empty response."

        async with session_context() as session:
            await create_chat_message(
                session,
                chat_session_id=chat_session_id,
                role="assistant",
                content=assistant_content,
            )

        await websocket.send_json(
            AssistantDoneEvent(content=assistant_content).model_dump(mode="json")
        )
