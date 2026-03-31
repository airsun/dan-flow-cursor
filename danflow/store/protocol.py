"""Store protocol — the interface all data backends implement."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class Store(Protocol):
    async def get_sessions(self, *, identity_filter: str | None = None) -> list[dict]:
        """Return session summaries with computed state."""
        ...

    async def get_session_detail(self, session_id: str) -> dict | None:
        """Return full message list for a session."""
        ...

    async def get_projects(self) -> list[dict]:
        """Return project summaries."""
        ...

    async def dismiss_session(self, session_key: str) -> None:
        """Mark a session as dismissed."""
        ...

    async def startup(self) -> None:
        """Called on app startup."""
        ...

    async def shutdown(self) -> None:
        """Called on app shutdown."""
        ...
