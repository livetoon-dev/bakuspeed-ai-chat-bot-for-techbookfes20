from __future__ import annotations

import asyncio
import inspect
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from qdrant_client import AsyncQdrantClient
from qdrant_client.http import models

from app.core.config import get_settings


EMBEDDING_DIMENSION = 384


@dataclass(frozen=True)
class RetrievedChunk:
    point_id: str
    document_id: str
    chunk_index: int
    content: str
    source: str | None
    score: float


class VectorStoreService:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._client = AsyncQdrantClient(
            url=self._settings.qdrant_url,
            api_key=self._settings.qdrant_api_key or None,
            timeout=self._settings.qdrant_timeout_seconds,
        )
        self._ensure_lock = asyncio.Lock()
        self._collection_ready = False

    async def warmup(self) -> None:
        await self.ensure_collection()

    async def close(self) -> None:
        maybe_awaitable = self._client.close()
        if inspect.isawaitable(maybe_awaitable):
            await maybe_awaitable

    async def ensure_collection(self) -> None:
        if self._collection_ready:
            return

        async with self._ensure_lock:
            if self._collection_ready:
                return

            collections = await self._client.get_collections()
            collection_names = {
                collection.name for collection in collections.collections
            }
            if self._settings.qdrant_collection in collection_names:
                collection_info = await self._client.get_collection(
                    self._settings.qdrant_collection
                )
                vector_params = collection_info.config.params.vectors
                if (
                    isinstance(vector_params, models.VectorParams)
                    and vector_params.size != EMBEDDING_DIMENSION
                ):
                    points_count = await self._client.count(
                        self._settings.qdrant_collection, exact=True
                    )
                    if points_count.count > 0:
                        raise RuntimeError(
                            "Existing Qdrant collection dimension does not match TorchScript embedding dimension."
                        )

                    await self._client.delete_collection(
                        self._settings.qdrant_collection
                    )
                    collection_names.remove(self._settings.qdrant_collection)

            if self._settings.qdrant_collection not in collection_names:
                await self._client.create_collection(
                    collection_name=self._settings.qdrant_collection,
                    vectors_config=models.VectorParams(
                        size=EMBEDDING_DIMENSION,
                        distance=models.Distance.COSINE,
                    ),
                )

            self._collection_ready = True

    async def upsert_document(
        self,
        *,
        document_id: str,
        chunks: list[str],
        vectors: list[list[float]],
        source: str | None,
    ) -> int:
        await self.ensure_collection()
        if len(chunks) != len(vectors):
            raise ValueError("Chunk and embedding counts did not match.")

        timestamp = datetime.now(timezone.utc).isoformat()
        points = [
            models.PointStruct(
                id=uuid4().hex,
                vector=vector,
                payload={
                    "document_id": document_id,
                    "chunk_index": index,
                    "content": chunk,
                    "source": source,
                    "created_at": timestamp,
                },
            )
            for index, (chunk, vector) in enumerate(zip(chunks, vectors))
        ]
        await self._client.upsert(
            collection_name=self._settings.qdrant_collection,
            wait=True,
            points=points,
        )
        return len(points)

    async def search(
        self, *, query_vector: list[float], limit: int, score_threshold: float
    ) -> list[RetrievedChunk]:
        await self.ensure_collection()
        response = await self._client.query_points(
            collection_name=self._settings.qdrant_collection,
            query=query_vector,
            limit=limit,
            score_threshold=score_threshold,
            with_payload=True,
        )

        chunks: list[RetrievedChunk] = []
        for result in response.points:
            payload = result.payload or {}
            chunks.append(
                RetrievedChunk(
                    point_id=str(result.id),
                    document_id=str(payload.get("document_id", "")),
                    chunk_index=int(payload.get("chunk_index", 0)),
                    content=str(payload.get("content", "")),
                    source=(str(payload["source"]) if payload.get("source") else None),
                    score=float(result.score),
                )
            )

        return chunks


vector_store_service = VectorStoreService()
