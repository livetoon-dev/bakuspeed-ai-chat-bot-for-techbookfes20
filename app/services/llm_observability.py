from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

from ddtrace.llmobs import LLMObs
from ddtrace.trace import Span


def _enabled() -> bool:
    return bool(getattr(LLMObs, "enabled", False))


@contextmanager
def workflow_span(*, name: str, session_id: str | None) -> Iterator[Span | None]:
    if not _enabled():
        yield None
        return

    with LLMObs.workflow(name=name, session_id=session_id) as span:
        yield span


@contextmanager
def retrieval_span(*, name: str, session_id: str | None) -> Iterator[Span | None]:
    if not _enabled():
        yield None
        return

    with LLMObs.retrieval(name=name, session_id=session_id) as span:
        yield span


@contextmanager
def embedding_span(
    *, name: str, session_id: str | None, model_name: str, model_provider: str
) -> Iterator[Span | None]:
    if not _enabled():
        yield None
        return

    with LLMObs.embedding(
        name=name,
        session_id=session_id,
        model_name=model_name,
        model_provider=model_provider,
    ) as span:
        yield span


def annotate_span(
    span: Span | None,
    *,
    input_data: Any = None,
    output_data: Any = None,
    metadata: dict[str, Any] | None = None,
    metrics: dict[str, int | float] | None = None,
    tags: dict[str, Any] | None = None,
) -> None:
    if span is None:
        return

    LLMObs.annotate(
        span=span,
        input_data=input_data,
        output_data=output_data,
        metadata=metadata,
        metrics=metrics,
        tags=tags,
    )
