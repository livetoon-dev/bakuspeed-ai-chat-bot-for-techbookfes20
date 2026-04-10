from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from time import perf_counter

from app.models.chat import ChatMessage
from app.schemas.chat import ChatResponseTimings
from app.services.llm import llm_service
from app.services.llm_observability import annotate_span, workflow_span
from app.services.rag import retrieve_hints_with_timings


@dataclass(frozen=True)
class AssistantResponseResult:
    content: str
    timings: ChatResponseTimings


async def generate_assistant_response(
    messages: list[ChatMessage],
    *,
    session_id: str | None = None,
    on_chunk: Callable[[str], Awaitable[None]] | None = None,
) -> AssistantResponseResult:
    total_started_at = perf_counter()
    latest_user_message = next(
        (message.content for message in reversed(messages) if message.role == "user"),
        "",
    )

    with workflow_span(name="chat_response", session_id=session_id) as span:
        retrieval = await retrieve_hints_with_timings(messages, session_id=session_id)

        llm_started_at = perf_counter()
        assistant_parts: list[str] = []
        async for chunk in llm_service.stream_chat_response(
            messages, retrieval_hints=retrieval.hints
        ):
            assistant_parts.append(chunk)
            if on_chunk is not None:
                await on_chunk(chunk)
        llm_ms = round((perf_counter() - llm_started_at) * 1000)

        assistant_content = "".join(assistant_parts).strip()
        if not assistant_content:
            assistant_content = "The assistant returned an empty response."

        total_ms = round((perf_counter() - total_started_at) * 1000)
        annotate_span(
            span,
            input_data=latest_user_message,
            output_data=assistant_content,
            metadata={
                "message_count": len(messages),
                "retrieval_hint_count": len(retrieval.hints),
            },
            metrics={
                "embeddings_ms": retrieval.embeddings_ms,
                "qdrant_search_ms": retrieval.qdrant_search_ms,
                "llm_ms": llm_ms,
                "total_ms": total_ms,
            },
        )

        return AssistantResponseResult(
            content=assistant_content,
            timings=ChatResponseTimings(
                embeddings_ms=retrieval.embeddings_ms,
                qdrant_search_ms=retrieval.qdrant_search_ms,
                llm_ms=llm_ms,
                total_ms=total_ms,
            ),
        )
