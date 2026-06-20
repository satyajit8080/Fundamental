"""
Async database engine + session.

The connection URL comes from settings.database_url:
  - Production:  postgresql+asyncpg://user:pass@host:5432/optionscope
  - Dev/local:   sqlite+aiosqlite:///./fundamentals.db   (no Postgres needed)

The fundamentals feature is OPTIONAL and isolated: if database_url is empty,
the DB layer simply isn't initialised and the fundamentals endpoints report
"not configured", leaving the rest of the app (options dashboard) untouched.
"""
from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.db.models import Base

_engine = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def is_configured() -> bool:
    return bool(settings.database_url)


def get_engine():
    global _engine, _sessionmaker
    if _engine is None:
        if not settings.database_url:
            raise RuntimeError("DATABASE_URL is not configured.")
        # echo off in prod; pool settings are sane defaults for a small app.
        _engine = create_async_engine(settings.database_url, echo=False, pool_pre_ping=True)
        _sessionmaker = async_sessionmaker(_engine, expire_on_commit=False, class_=AsyncSession)
    return _engine


def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    if _sessionmaker is None:
        get_engine()
    assert _sessionmaker is not None
    return _sessionmaker


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency: yields a session, ensures it's closed."""
    sm = get_sessionmaker()
    async with sm() as session:
        yield session


async def init_models() -> None:
    """Create tables if they don't exist. In production you'd use Alembic
    migrations; this create_all is for first-run / dev convenience and is safe
    to call repeatedly (only creates missing tables)."""
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def dispose_engine() -> None:
    global _engine, _sessionmaker
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _sessionmaker = None
