"""Session API — delegates to whichever Store is active."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from ..auth import require_hub_data_auth
from ..models import Identity

router = APIRouter(prefix="/api", tags=["sessions"])


@router.get("/sessions")
async def list_sessions(
    request: Request,
    identity: str | None = Query(None),
    _: Identity | None = Depends(require_hub_data_auth),
):
    store = request.app.state.store
    return await store.get_sessions(identity_filter=identity)


@router.get("/session/{session_id:path}")
async def get_session(
    request: Request,
    session_id: str,
    _: Identity | None = Depends(require_hub_data_auth),
):
    store = request.app.state.store
    result = await store.get_session_detail(session_id)
    if result is None:
        raise HTTPException(404, "Session not found")
    return result


@router.get("/projects")
async def list_projects(
    request: Request,
    _: Identity | None = Depends(require_hub_data_auth),
):
    store = request.app.state.store
    return await store.get_projects()


@router.post("/dismiss/{session_key:path}")
async def dismiss_session(
    request: Request,
    session_key: str,
    _: Identity | None = Depends(require_hub_data_auth),
):
    store = request.app.state.store
    await store.dismiss_session(session_key)
    return {"ok": True}
