"""Database engine and session factory — initialized only when DB is configured."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from .config import settings

logger = logging.getLogger("danflow.db")

engine = None
async_session_factory = None

if settings.has_db:
    engine = create_async_engine(settings.database_url, echo=False)
    async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db():
    """FastAPI dependency for DB session."""
    if async_session_factory is None:
        raise RuntimeError("Database not configured")
    async with async_session_factory() as session:
        yield session


async def get_db_optional():
    """Yield a session when DB is configured; otherwise None.

    Use for dependencies that must run on both MemoryStore (no DB) and DBStore paths,
    so FastAPI does not resolve ``get_db`` (which raises) before the handler can branch.
    """
    if async_session_factory is None:
        yield None
        return
    async with async_session_factory() as session:
        yield session


def run_migrations():
    """Run alembic upgrade head. Package must include alembic.ini + migrations/ (see pyproject package-data)."""
    pkg_root = Path(__file__).resolve().parent
    alembic_ini = pkg_root / "alembic.ini"
    if not alembic_ini.exists():
        msg = (
            f"alembic.ini missing at {alembic_ini}. "
            "Rebuild/install with migrations bundled (pyproject [tool.setuptools.package-data])."
        )
        logger.error(msg)
        raise RuntimeError(msg)
    try:
        subprocess.run(
            ["alembic", "-c", str(alembic_ini), "upgrade", "head"],
            cwd=str(pkg_root),
            check=True,
            capture_output=True,
            text=True,
        )
        logger.info("Database migrations complete")
    except subprocess.CalledProcessError as e:
        logger.error("Migration failed: %s", e.stderr)
        raise RuntimeError(e.stderr or str(e)) from e
    except FileNotFoundError as e:
        msg = "alembic CLI not found; install the danflow package with alembic dependency."
        logger.error(msg)
        raise RuntimeError(msg) from e
