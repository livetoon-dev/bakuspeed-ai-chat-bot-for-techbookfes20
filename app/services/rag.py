from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Sequence
from uuid import uuid4

from app.core.config import get_settings
from app.models.chat import ChatMessage
from app.services.chunking import chunk_text
from app.services.embeddings import embedding_service
from app.services.llm_observability import annotate_span, retrieval_span
from app.services.vector_store import vector_store_service


settings = get_settings()


@dataclass(frozen=True)
class RetrievalHint:
    content: str
    score: float
    source: str | None


@dataclass(frozen=True)
class RetrievalResult:
    hints: list[RetrievalHint]
    embeddings_ms: int
    qdrant_search_ms: int


def _build_recent_turn_texts(messages: Sequence[ChatMessage]) -> list[str]:
    for message in reversed(messages):
        if message.role != "user":
            continue

        content = message.content.strip()
        if content:
            return [content]

    return []


async def ingest_document(*, content: str, source: str | None) -> tuple[str, int]:
    chunks = chunk_text(
        content,
        soft_limit=settings.rag_chunk_soft_limit,
        hard_limit=settings.rag_chunk_hard_limit,
        overlap=settings.rag_chunk_overlap,
    )
    if not chunks:
        raise ValueError("Document content must not be empty.")

    document_id = uuid4().hex
    vectors = await embedding_service.embed_documents(chunks)
    chunk_count = await vector_store_service.upsert_document(
        document_id=document_id,
        chunks=chunks,
        vectors=vectors,
        source=source,
    )
    return document_id, chunk_count


async def retrieve_hints_with_timings(
    messages: Sequence[ChatMessage],
    *,
    session_id: str | None = None,
) -> RetrievalResult:
    turn_texts = _build_recent_turn_texts(messages)
    if not turn_texts:
        return RetrievalResult(hints=[], embeddings_ms=0, qdrant_search_ms=0)

    embeddings_started_at = perf_counter()
    query_vectors = await embedding_service.embed_queries(
        turn_texts, session_id=session_id
    )
    embeddings_ms = round((perf_counter() - embeddings_started_at) * 1000)

    with retrieval_span(name="qdrant_retrieval", session_id=session_id) as span:
        qdrant_started_at = perf_counter()
        hints: list[RetrievalHint] = []
        seen_chunks: set[tuple[str, int]] = set()
        output_documents: list[dict[str, object]] = []

        for query_vector in query_vectors:
            results = await vector_store_service.search(
                query_vector=query_vector,
                limit=settings.rag_search_limit,
                score_threshold=settings.rag_similarity_threshold,
            )
            for result in results:
                chunk_key = (result.document_id, result.chunk_index)
                if chunk_key in seen_chunks or not result.content:
                    continue

                seen_chunks.add(chunk_key)
                hints.append(
                    RetrievalHint(
                        content=result.content,
                        score=result.score,
                        source=result.source,
                    )
                )
                output_documents.append(
                    {
                        "id": f"{result.document_id}:{result.chunk_index}",
                        "name": result.source or result.document_id,
                        "text": result.content,
                        "score": result.score,
                    }
                )

        qdrant_search_ms = round((perf_counter() - qdrant_started_at) * 1000)
        annotate_span(
            span,
            input_data=turn_texts,
            output_data=output_documents[: settings.rag_max_hints],
            metadata={
                "qdrant_collection": settings.qdrant_collection,
                "similarity_threshold": settings.rag_similarity_threshold,
            },
            metrics={
                "query_count": len(turn_texts),
                "result_count": len(output_documents[: settings.rag_max_hints]),
                "qdrant_search_ms": qdrant_search_ms,
            },
            tags={
                "vector_db": "qdrant",
            },
        )

    hints.sort(key=lambda hint: hint.score, reverse=True)
    return RetrievalResult(
        hints=hints[: settings.rag_max_hints],
        embeddings_ms=embeddings_ms,
        qdrant_search_ms=qdrant_search_ms,
    )


async def retrieve_hints(messages: Sequence[ChatMessage]) -> list[RetrievalHint]:
    return (await retrieve_hints_with_timings(messages)).hints
