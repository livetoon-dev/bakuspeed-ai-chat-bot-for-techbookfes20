from __future__ import annotations

import asyncio
import logging
from collections import OrderedDict

import torch
import torch.nn.functional as F
from tokenizers import Tokenizer

from app.core.config import get_settings
from app.services.llm_observability import annotate_span, embedding_span


QUERY_PREFIX = "検索クエリ: "
DOCUMENT_PREFIX = "検索文書: "
QUERY_CACHE_SIZE = 256


logger = logging.getLogger(__name__)


class EmbeddingService:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._model: torch.jit.ScriptModule | None = None
        self._tokenizer: Tokenizer | None = None
        self._load_lock = asyncio.Lock()
        self._encode_semaphore = asyncio.Semaphore(1)
        self._query_cache_lock = asyncio.Lock()
        self._query_cache: OrderedDict[str, list[float]] = OrderedDict()

    async def warmup(self) -> None:
        await self.embed_queries(["RAG warmup"])

    async def embed_queries(
        self, queries: list[str], *, session_id: str | None = None
    ) -> list[list[float]]:
        prefixed = [
            f"{QUERY_PREFIX}{query.strip()}" for query in queries if query.strip()
        ]
        return await self._encode_queries(prefixed, session_id=session_id)

    async def embed_documents(
        self, documents: list[str], *, session_id: str | None = None
    ) -> list[list[float]]:
        prefixed = [
            f"{DOCUMENT_PREFIX}{document.strip()}"
            for document in documents
            if document.strip()
        ]
        return await self._encode(prefixed, session_id=session_id, kind="document")

    async def _ensure_assets_loaded(self) -> None:
        if self._model is not None and self._tokenizer is not None:
            return

        async with self._load_lock:
            if self._model is None or self._tokenizer is None:
                self._model, self._tokenizer = await asyncio.to_thread(
                    self._load_assets
                )

    def _load_assets(self) -> tuple[torch.jit.ScriptModule, Tokenizer]:
        logger.info(
            "Loading TorchScript embedding assets from %s and %s",
            self._settings.embedding_model_path,
            self._settings.embedding_tokenizer_path,
        )
        tokenizer = Tokenizer.from_file(str(self._settings.embedding_tokenizer_path))
        model = torch.jit.load(
            str(self._settings.embedding_model_path), map_location="cpu"
        )
        model.eval()
        return model, tokenizer

    def _get_loaded_assets(self) -> tuple[torch.jit.ScriptModule, Tokenizer]:
        if self._model is None or self._tokenizer is None:
            raise RuntimeError("Embedding assets are not loaded.")
        return self._model, self._tokenizer

    async def _encode_queries(
        self, texts: list[str], *, session_id: str | None = None
    ) -> list[list[float]]:
        if not texts:
            return []

        results: list[list[float] | None] = [None] * len(texts)
        missing_texts: list[str] = []
        missing_indexes: list[int] = []

        async with self._query_cache_lock:
            for index, text in enumerate(texts):
                cached = self._query_cache.get(text)
                if cached is None:
                    missing_texts.append(text)
                    missing_indexes.append(index)
                    continue

                self._query_cache.move_to_end(text)
                results[index] = cached.copy()

        if missing_texts:
            encoded_vectors = await self._encode(
                missing_texts, session_id=session_id, kind="query"
            )

            async with self._query_cache_lock:
                for text, vector in zip(missing_texts, encoded_vectors):
                    self._query_cache[text] = vector
                    self._query_cache.move_to_end(text)
                    if len(self._query_cache) > QUERY_CACHE_SIZE:
                        self._query_cache.popitem(last=False)

            for index, vector in zip(missing_indexes, encoded_vectors):
                results[index] = vector

        return [vector if vector is not None else [] for vector in results]

    async def _encode(
        self, texts: list[str], *, session_id: str | None = None, kind: str
    ) -> list[list[float]]:
        if not texts:
            return []

        await self._ensure_assets_loaded()
        model, tokenizer = self._get_loaded_assets()

        with embedding_span(
            name=f"ruri_torchscript_{kind}_embedding",
            session_id=session_id,
            model_name=self._settings.embedding_model_name,
            model_provider="custom_torchscript",
        ) as span:
            async with self._encode_semaphore:
                vectors = await asyncio.to_thread(
                    self._encode_sync, model, tokenizer, texts
                )

            annotate_span(
                span,
                input_data=texts,
                metadata={
                    "embedding_kind": kind,
                    "dimension": len(vectors[0]) if vectors else 0,
                },
                metrics={
                    "input_count": len(texts),
                },
                tags={
                    "embedding_kind": kind,
                },
            )
            return vectors

    def _encode_sync(
        self, model: torch.jit.ScriptModule, tokenizer: Tokenizer, texts: list[str]
    ) -> list[list[float]]:
        encodings = tokenizer.encode_batch(texts)
        max_length = max(len(encoding.ids) for encoding in encodings)
        input_ids = torch.zeros((len(encodings), max_length), dtype=torch.int64)
        attention_mask = torch.zeros_like(input_ids)

        for row_index, encoding in enumerate(encodings):
            token_ids = encoding.ids[:max_length]
            token_length = len(token_ids)
            if token_length == 0:
                continue

            input_ids[row_index, :token_length] = torch.tensor(
                token_ids, dtype=torch.int64
            )
            attention_mask[row_index, :token_length] = 1

        with torch.inference_mode():
            vectors = model(input_ids, attention_mask)
            normalized = F.normalize(vectors, p=2, dim=1)

        return normalized.to(dtype=torch.float32).cpu().tolist()


embedding_service = EmbeddingService()
