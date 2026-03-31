"""Store factory — selects MemoryStore or DBStore based on config."""

from __future__ import annotations

from ..config import settings
from .protocol import Store


def create_store() -> Store:
    if settings.has_db:
        from ..database import async_session_factory
        from .db import DBStore
        return DBStore(async_session_factory)
    else:
        from .memory import MemoryStore
        return MemoryStore(settings.jsonl_sources)
