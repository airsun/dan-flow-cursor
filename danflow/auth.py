"""Conditional token auth — active only when DB + identities exist."""

import hashlib
import secrets

from fastapi import Depends, HTTPException, Header
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .database import get_db_optional
from .models import Identity


def generate_token() -> str:
    return "df_" + secrets.token_hex(20)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def get_current_identity(
    authorization: str | None = Header(None),
    db: AsyncSession | None = Depends(get_db_optional),
) -> Identity:
    if not settings.has_db or db is None:
        raise HTTPException(503, "Authentication requires database")

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Token required")

    token = authorization[7:]
    token_h = hash_token(token)

    result = await db.execute(
        select(Identity).where(Identity.token_hash == token_h)
    )
    identity = result.scalar_one_or_none()

    if identity is None:
        raise HTTPException(status_code=401, detail="Invalid token")
    if not identity.enabled:
        raise HTTPException(status_code=403, detail="Identity disabled")

    return identity


async def require_hub_data_auth(
    authorization: str | None = Header(None),
    db: AsyncSession | None = Depends(get_db_optional),
) -> Identity | None:
    """Require Bearer token when DB exists and at least one identity is seeded (hub data is not public)."""
    if not settings.has_db or db is None:
        return None
    cnt = await db.scalar(select(func.count(Identity.id)))
    if not cnt:
        return None
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Token required")
    token = authorization[7:]
    token_h = hash_token(token)
    result = await db.execute(select(Identity).where(Identity.token_hash == token_h))
    identity = result.scalar_one_or_none()
    if identity is None:
        raise HTTPException(status_code=401, detail="Invalid token")
    if not identity.enabled:
        raise HTTPException(status_code=403, detail="Identity disabled")
    return identity


async def require_admin(
    identity: Identity = Depends(get_current_identity),
) -> Identity:
    if not identity.is_admin:
        raise HTTPException(status_code=403, detail="Admin required")
    return identity
