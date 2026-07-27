"""Warstwa dostępu do PostgreSQL (async SQLAlchemy) — Faza 2.

Rola `gateway` jest data plane + control plane (Opcja 1): tu żyje połączenie
do bazy merchantów. Moduł jest wspólny dla ról, bo `worker` (Faza 3) też będzie
czytał profile merchantów. Silnik asynchroniczny (asyncpg) spójny z async
FastAPI/httpx.
"""
from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from .config import settings
from .models import Base

engine = create_async_engine(settings.database_url, pool_pre_ping=True)
async_session = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """Zależność FastAPI: sesja na żądanie (commit/rollback po stronie wywołującego)."""
    async with async_session() as session:
        yield session


async def init_models() -> None:
    """Tworzy tabele jeśli nie istnieją (MVP).

    Docelowo zastąpione migracjami Alembic (checkbox w planie) — na razie szybkie
    `create_all`, by warstwa danych działała end-to-end.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
