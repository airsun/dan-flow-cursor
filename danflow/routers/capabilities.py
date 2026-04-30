"""GET /api/capabilities — field-based, no mode concept."""

from __future__ import annotations

from fastapi import APIRouter, Header, Request

from ..config import settings

router = APIRouter(prefix="/api", tags=["capabilities"])


@router.get("/capabilities")
async def capabilities(
    request: Request,
    authorization: str | None = Header(None),
):
    store = request.app.state.store
    result: dict = {}

    if settings.self_identity:
        result["identity"] = settings.self_identity

    if settings.has_db:
        result["identityManagement"] = True
        result["syncEnabled"] = True

        if authorization and authorization.startswith("Bearer "):
            from ..auth import hash_token
            from ..database import async_session_factory
            from ..models import Identity
            from sqlalchemy import select

            token_h = hash_token(authorization[7:])
            async with async_session_factory() as db:
                row = await db.execute(
                    select(Identity).where(Identity.token_hash == token_h)
                )
                ident = row.scalar_one_or_none()
                if ident and ident.enabled:
                    result["identity"] = {
                        "id": str(ident.id),
                        "name": ident.name,
                        "callSign": ident.call_sign,
                        "isAdmin": ident.is_admin,
                    }

    return result
