from __future__ import annotations

from datetime import datetime
from typing import Literal

from sqlmodel import SQLModel


class ChatSessionResponse(SQLModel):
    chat_session_id: str


class ChatMessageCreate(SQLModel):
    content: str


class ChatResponseTimings(SQLModel):
    embeddings_ms: int
    qdrant_search_ms: int
    llm_ms: int
    total_ms: int


class ChatReplyResponse(SQLModel):
    content: str
    created_at: datetime
    timings: ChatResponseTimings


class ChatMessageRead(SQLModel):
    role: str
    content: str
    created_at: datetime


class HistoryEvent(SQLModel):
    type: Literal["history"] = "history"
    messages: list[ChatMessageRead]


class AssistantChunkEvent(SQLModel):
    type: Literal["assistant_chunk"] = "assistant_chunk"
    content: str


class AssistantDoneEvent(SQLModel):
    type: Literal["assistant_done"] = "assistant_done"
    content: str
    timings: ChatResponseTimings


class ErrorEvent(SQLModel):
    type: Literal["error"] = "error"
    message: str


class UserMessageEvent(SQLModel):
    type: Literal["user_message"]
    content: str
