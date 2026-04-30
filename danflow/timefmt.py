"""ISO-8601 helpers for API responses (session activity and message timestamps)."""

from __future__ import annotations

from datetime import datetime, timezone


def iso_from_datetime(dt: datetime | None) -> str | None:
    """UTC ISO string with Z suffix, or None if dt is missing."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.isoformat().replace("+00:00", "Z")


def iso_from_unix(ts: float) -> str | None:
    """Unix epoch (seconds) → UTC ISO Z."""
    if not ts or ts <= 0:
        return None
    dt = datetime.fromtimestamp(ts, tz=timezone.utc)
    return dt.isoformat().replace("+00:00", "Z")


def normalize_message_ts(raw: str | None) -> str | None:
    """Best-effort parse of stored message timestamp → UTC ISO Z. Returns None if unparseable."""
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None

    try:
        iso = s
        if iso.endswith("Z"):
            iso = iso[:-1] + "+00:00"
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        else:
            dt = dt.astimezone(timezone.utc)
        return dt.isoformat().replace("+00:00", "Z")
    except ValueError:
        pass

    try:
        ts = float(s)
        dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        return dt.isoformat().replace("+00:00", "Z")
    except ValueError:
        return None
