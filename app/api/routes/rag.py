from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.schemas.rag import RagDocumentCreate, RagDocumentCreateResponse
from app.services.rag import ingest_document


router = APIRouter(tags=["rag"])


@router.post(
    "/rag-documents",
    response_model=RagDocumentCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_rag_document(
    payload: RagDocumentCreate,
) -> RagDocumentCreateResponse:
    content = payload.content.strip()
    source = payload.source.strip() if payload.source else None
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document content must not be empty.",
        )

    try:
        document_id, chunk_count = await ingest_document(content=content, source=source)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    return RagDocumentCreateResponse(document_id=document_id, chunk_count=chunk_count)
