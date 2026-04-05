from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings


settings = get_settings()


def _default_ssl_ca_path() -> Optional[str]:
    for candidate in (
        "/etc/ssl/certs/ca-certificates.crt",
        "/etc/ssl/cert.pem",
    ):
        if Path(candidate).exists():
            return candidate
    return None


def get_database_connect_args() -> dict[str, Any]:
    ssl_ca = settings.database_ssl_ca or _default_ssl_ca_path()
    if ssl_ca and "tidbcloud.com" in settings.database_url:
        return {"ssl": {"ca": ssl_ca}}
    return {}


engine = create_async_engine(
    settings.database_url,
    pool_pre_ping=True,
    connect_args=get_database_connect_args(),
)
session_factory = async_sessionmaker(
    engine, expire_on_commit=False, class_=AsyncSession
)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session


@asynccontextmanager
async def session_context() -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session


async def close_engine() -> None:
    await engine.dispose()
