from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from time import perf_counter

from app.models.chat import ChatMessage
from app.schemas.chat import ChatResponseTimings
from app.services.llm import llm_service
from app.services.rag import retrieve_hints_with_timings


@dataclass(frozen=True)
class AssistantResponseResult:
    content: str
    timings: ChatResponseTimings


async def generate_assistant_response(
    messages: list[ChatMessage],
    *,
    on_chunk: Callable[[str], Awaitable[None]] | None = None,
) -> AssistantResponseResult:
    total_started_at = perf_counter()
    retrieval = await retrieve_hints_with_timings(messages)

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

    return AssistantResponseResult(
        content=assistant_content,
        timings=ChatResponseTimings(
            embeddings_ms=retrieval.embeddings_ms,
            qdrant_search_ms=retrieval.qdrant_search_ms,
            llm_ms=llm_ms,
            total_ms=round((perf_counter() - total_started_at) * 1000),
        ),
    )
