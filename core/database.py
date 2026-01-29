# core/database.py
"""
Configuration de la base de données et gestion des sessions.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from core.config import SETTINGS

__all__ = ["engine", "SessionLocal", "get_session", "AsyncSession"]

# ============================= ENGINE / SESSION ===============================

engine = create_async_engine(
    SETTINGS.db_dsn,
    future=True,
    pool_pre_ping=True,
)

SessionLocal = async_sessionmaker(
    engine,
    expire_on_commit=False,
    class_=AsyncSession,
)


async def get_session() -> AsyncSession:
    """Dependency pour obtenir une session de base de données."""
    async with SessionLocal() as session:
        yield session
