from contextlib import asynccontextmanager
from pathlib import Path
import subprocess
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from .config import settings

logger = logging.getLogger("danflow")

STATIC_HTML = Path(settings.STATIC_HTML_PATH)


def run_migrations():
    """Run alembic upgrade head using sync DB URL."""
    try:
        subprocess.run(
            ["alembic", "upgrade", "head"],
            cwd="/app",
            check=True,
            capture_output=True,
            text=True,
        )
        logger.info("Database migrations complete")
    except subprocess.CalledProcessError as e:
        logger.error("Migration failed: %s", e.stderr)
        raise


async def check_db():
    """Verify DB is reachable; raise with actionable message on failure."""
    from .database import engine
    from sqlalchemy import text

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception as e:
        msg = (
            f"Cannot connect to database: {e}\n"
            "  If using local DB:    docker compose --profile local-db up\n"
            "  If using external DB: set DATABASE_URL environment variable"
        )
        logger.error(msg)
        raise RuntimeError(msg) from e


@asynccontextmanager
async def lifespan(app: FastAPI):
    await check_db()
    run_migrations()
    yield


app = FastAPI(title="Dan Flow Server", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


from .routers import identities, sync, sessions, health as health_router  # noqa: E402

app.include_router(identities.router)
app.include_router(sync.router)
app.include_router(sessions.router)
app.include_router(health_router.router)


@app.get("/api/capabilities")
async def capabilities(authorization: str | None = None):
    from .auth import hash_token
    from .database import async_session_factory
    from .models import Identity
    from sqlalchemy import select

    base = {"mode": "server"}

    if authorization and authorization.startswith("Bearer "):
        token_h = hash_token(authorization[7:])
        async with async_session_factory() as db:
            result = await db.execute(
                select(Identity).where(Identity.token_hash == token_h)
            )
            ident = result.scalar_one_or_none()
            if ident and ident.enabled:
                base["identity"] = {
                    "name": ident.name,
                    "callSign": ident.call_sign,
                    "isAdmin": ident.is_admin,
                }
    return base


@app.get("/{full_path:path}")
async def serve_frontend(request: Request, full_path: str):
    if STATIC_HTML.is_file():
        return FileResponse(STATIC_HTML, media_type="text/html")
    return JSONResponse({"error": "frontend not found", "hint": str(STATIC_HTML)}, status_code=404)
