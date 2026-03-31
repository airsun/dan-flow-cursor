"""FastAPI app factory — the unified Hub entry point."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from .config import settings
from .store import create_store

logger = logging.getLogger("danflow")


@asynccontextmanager
async def lifespan(app: FastAPI):
    store = create_store()

    if settings.has_db:
        from .database import run_migrations
        from sqlalchemy import text
        from .database import engine

        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        except Exception as e:
            msg = (
                f"Cannot connect to database: {e}\n"
                "  Set DB_HOST/DB_PASSWORD/… environment variables"
            )
            logger.error(msg)
            raise RuntimeError(msg) from e

        run_migrations()

    await store.startup()
    app.state.store = store

    yield

    await store.shutdown()


def create_app() -> FastAPI:
    app = FastAPI(
        title="Dan Flow Hub",
        version="0.2.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    from .routers import capabilities, health, sessions
    app.include_router(capabilities.router)
    app.include_router(sessions.router)
    app.include_router(health.router)

    if settings.has_db:
        from .routers import identities, sync
        app.include_router(identities.router)
        app.include_router(sync.router)

    static_html = settings.static_html

    @app.get("/{full_path:path}")
    async def serve_frontend(request: Request, full_path: str):
        if static_html.is_file():
            return FileResponse(static_html, media_type="text/html")
        return JSONResponse(
            {"error": "frontend not found", "hint": str(static_html)},
            status_code=404,
        )

    return app
