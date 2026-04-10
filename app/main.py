from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes.chat_sessions import router as chat_session_router
from app.api.routes.rag import router as rag_router
from app.api.websocket import router as websocket_router
from app.core.config import get_settings
from app.core.db import close_engine
from app.services.embeddings import embedding_service
from app.services.vector_store import vector_store_service


settings = get_settings()
logger = logging.getLogger(__name__)
app = FastAPI(title=settings.app_name)

app.include_router(chat_session_router)
app.include_router(rag_router)
app.include_router(websocket_router)

assets_dir = settings.frontend_dist_dir / "assets"
if assets_dir.exists():
    app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")


async def _warm_services_in_background() -> None:
    try:
        await vector_store_service.warmup()
        await embedding_service.warmup()
    except Exception:
        logger.exception("Background RAG warmup failed")


@app.on_event("startup")
async def startup_event() -> None:
    asyncio.create_task(_warm_services_in_background())


@app.on_event("shutdown")
async def shutdown_event() -> None:
    await vector_store_service.close()
    await close_engine()


def _frontend_index() -> Path:
    return settings.frontend_dist_dir / "index.html"


@app.get("/", include_in_schema=False)
async def serve_frontend_root():
    index_file = _frontend_index()
    if index_file.exists():
        return FileResponse(index_file)

    return JSONResponse(
        status_code=503,
        content={
            "message": "Frontend build is not available yet. Run `npm run build` inside frontend/."
        },
    )


@app.get("/{full_path:path}", include_in_schema=False)
async def serve_frontend(full_path: str):
    if full_path.startswith(
        (
            "chat-session",
            "health",
            "rag-documents",
            "ws",
            "docs",
            "redoc",
            "openapi.json",
        )
    ):
        return JSONResponse(status_code=404, content={"message": "Not found"})

    index_file = _frontend_index()
    if index_file.exists():
        return FileResponse(index_file)

    return JSONResponse(
        status_code=404, content={"message": f"Unknown path: {full_path}"}
    )
