from __future__ import annotations

from typing import Optional

from sqlmodel import SQLModel


class RagDocumentCreate(SQLModel):
    content: str
    source: Optional[str] = None


class RagDocumentCreateResponse(SQLModel):
    document_id: str
    chunk_count: int
