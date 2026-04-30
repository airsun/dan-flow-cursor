"""Unified Hub configuration.

DB is optional: when DATABASE_URL / DB_HOST are set, DBStore is used.
Otherwise MemoryStore reads local JSONL.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings
from sqlalchemy.engine import URL, make_url


class _IdentityConfig(BaseSettings):
    """Self-identity from local config (works without DB)."""
    DANFLOW_IDENTITY_NAME: Optional[str] = None
    DANFLOW_IDENTITY_CALLSIGN: Optional[str] = None

    model_config = {"env_prefix": "", "case_sensitive": True}


class Settings(BaseSettings):
    DATABASE_URL: Optional[str] = None
    DB_HOST: Optional[str] = None
    DB_PORT: int = 5432
    DB_USER: str = "danflow"
    DB_PASSWORD: str = "danflow"
    DB_NAME: str = "danflow"

    PORT: int = 0  # 0 = auto (8000 with DB, 7890 without)

    # OpenAI-compatible chat API (call sign suggestions). Optional; unset → deterministic fallback.
    DANFLOW_LLM_BASE_URL: Optional[str] = None
    DANFLOW_LLM_API_KEY: str = ""
    DANFLOW_LLM_MODEL: str = "gpt-4o-mini"
    DANFLOW_LLM_TIMEOUT: float = 15.0

    DANFLOW_CLAUDE_API_KEY: str = ""  # deprecated: use DANFLOW_LLM_API_KEY; still used as key fallback

    STATIC_HTML_PATH: str = ""

    DANFLOW_SOURCES: str = ""

    DANFLOW_IDENTITY_NAME: Optional[str] = None
    DANFLOW_IDENTITY_CALLSIGN: Optional[str] = None

    model_config = {"env_prefix": "", "case_sensitive": True}

    @field_validator("DB_USER", "DB_PASSWORD", "DB_NAME", "DB_HOST", "DATABASE_URL", mode="before")
    @classmethod
    def _strip_db_strings(cls, v):
        # .env / shell 里常见尾随换行，会导致认证失败且难以察觉
        if isinstance(v, str):
            return v.strip()
        return v

    @property
    def has_db(self) -> bool:
        return bool(self.DATABASE_URL or self.DB_HOST)

    @property
    def database_url(self) -> URL:
        if self.DATABASE_URL:
            return make_url(self.DATABASE_URL)
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.DB_USER,
            password=self.DB_PASSWORD,
            host=self.DB_HOST or "localhost",
            port=self.DB_PORT,
            database=self.DB_NAME,
        )

    @property
    def database_url_sync(self) -> URL:
        """Sync URL for Alembic / tooling. Uses psycopg v3 (not psycopg2)."""
        u = self.database_url
        if u.drivername in ("postgresql", "postgresql+asyncpg"):
            return u.set(drivername="postgresql+psycopg")
        if u.drivername.startswith("postgresql+"):
            return u.set(drivername="postgresql+psycopg")
        return u

    @property
    def resolved_port(self) -> int:
        if self.PORT:
            return self.PORT
        return 8000 if self.has_db else 7890

    @property
    def static_html(self) -> Path:
        if self.STATIC_HTML_PATH:
            return Path(self.STATIC_HTML_PATH)
        here = Path(__file__).resolve().parent.parent
        return here / "session-hub.html"

    @property
    def jsonl_sources(self) -> list[dict]:
        if self.DANFLOW_SOURCES:
            import json
            return json.loads(self.DANFLOW_SOURCES)
        home = Path.home()
        return [
            {"type": "cursor", "path": str(home / ".cursor" / "projects")},
            {"type": "claude", "path": str(home / ".claude" / "projects")},
            {"type": "codex", "path": str(home / ".codex" / "sessions")},
            {"type": "codex", "path": str(home / ".codex" / "archived_sessions")},
        ]

    @property
    def self_identity(self) -> dict | None:
        if self.DANFLOW_IDENTITY_NAME:
            return {
                "name": self.DANFLOW_IDENTITY_NAME,
                "callSign": self.DANFLOW_IDENTITY_CALLSIGN,
            }
        return None

    @property
    def llm_api_key(self) -> str:
        return (self.DANFLOW_LLM_API_KEY or self.DANFLOW_CLAUDE_API_KEY or "").strip()

    @property
    def llm_base_url(self) -> str:
        """Base URL with /v1 suffix (no trailing slash). Default OpenAI when key is set."""
        raw = (self.DANFLOW_LLM_BASE_URL or "").strip().rstrip("/")
        if raw:
            return raw
        return "https://api.openai.com/v1"

    @property
    def llm_chat_completions_url(self) -> str:
        return f"{self.llm_base_url}/chat/completions"

    @property
    def llm_enabled_for_callsign(self) -> bool:
        return bool(self.llm_api_key)

    @model_validator(mode="after")
    def _resolve_port(self):
        if not self.PORT:
            object.__setattr__(self, "PORT", 8000 if self.has_db else 7890)
        return self


settings = Settings()
