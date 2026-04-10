from __future__ import annotations

import re
from collections.abc import Iterable


def _normalize_text(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


def _split_paragraphs(text: str) -> list[str]:
    return [
        paragraph.strip()
        for paragraph in re.split(r"\n\s*\n+", text)
        if paragraph.strip()
    ]


def _split_sentences(text: str) -> list[str]:
    return [
        sentence.strip()
        for sentence in re.split(r"(?<=[。！？.!?])", text)
        if sentence.strip()
    ]


def _group_segments(
    segments: Iterable[str], *, soft_limit: int, separator: str
) -> list[str]:
    chunks: list[str] = []
    current: list[str] = []
    current_length = 0

    for raw_segment in segments:
        segment = raw_segment.strip()
        if not segment:
            continue

        separator_length = len(separator) if current else 0
        projected_length = current_length + separator_length + len(segment)
        if current and projected_length > soft_limit:
            chunks.append(separator.join(current))
            current = [segment]
            current_length = len(segment)
            continue

        current.append(segment)
        current_length = projected_length

    if current:
        chunks.append(separator.join(current))

    return chunks


def _split_with_overlap(text: str, *, chunk_size: int, overlap: int) -> list[str]:
    chunks: list[str] = []
    start = 0
    text_length = len(text)

    while start < text_length:
        end = min(start + chunk_size, text_length)
        chunks.append(text[start:end].strip())
        if end >= text_length:
            break
        start = max(end - overlap, start + 1)

    return [chunk for chunk in chunks if chunk]


def chunk_text(
    text: str, *, soft_limit: int, hard_limit: int, overlap: int
) -> list[str]:
    normalized = _normalize_text(text)
    if not normalized:
        return []

    paragraphs = _split_paragraphs(normalized)
    if not paragraphs:
        paragraphs = [normalized]

    prepared_segments: list[str] = []
    for paragraph in paragraphs:
        if len(paragraph) <= hard_limit:
            prepared_segments.append(paragraph)
            continue

        sentences = _split_sentences(paragraph)
        if len(sentences) > 1:
            prepared_segments.extend(
                _group_segments(sentences, soft_limit=soft_limit, separator="")
            )
            continue

        prepared_segments.extend(
            _split_with_overlap(paragraph, chunk_size=hard_limit, overlap=overlap)
        )

    chunks: list[str] = []
    for chunk in _group_segments(
        prepared_segments, soft_limit=soft_limit, separator="\n\n"
    ):
        if len(chunk) <= hard_limit:
            chunks.append(chunk)
            continue

        chunks.extend(
            _split_with_overlap(chunk, chunk_size=hard_limit, overlap=overlap)
        )

    return chunks
