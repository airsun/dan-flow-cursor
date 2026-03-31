"""CLI entry point — `danflow serve`."""

from __future__ import annotations

import argparse
import sys


def _run_db_check():
    """Print effective DB settings (masked) and test psycopg connect — same stack as Alembic."""
    from sqlalchemy import create_engine, text

    from .config import settings

    if not settings.has_db:
        print("has_db: false (set DB_HOST or DATABASE_URL)")
        sys.exit(2)

    url = settings.database_url
    sync_url = settings.database_url_sync
    via = "DATABASE_URL" if settings.DATABASE_URL else "DB_*"

    def _mask_password(u):
        s = str(u.render_as_string(hide_password=False))
        if u.password:
            p = u.password
            s = s.replace(p, f"***({len(p)} chars)***")
        return s

    print("Effective DB configuration (same as Hub + Alembic subprocess):")
    print(f"  source: {via}")
    print(f"  driver (async app): {url.drivername}")
    print(f"  driver (migrations): {sync_url.drivername}")
    print(f"  host: {url.host!r}  port: {url.port}  user: {url.username!r}  database: {url.database!r}")
    if settings.DATABASE_URL:
        print("  note: DATABASE_URL is set — DB_USER / DB_PASSWORD / DB_NAME are ignored for the URL.")
    pw = url.password or ""
    print(f"  password: {'(empty)' if not pw else f'{len(pw)} chars'}")

    masked = _mask_password(sync_url)
    print(f"  sync URL (masked): {masked}")

    try:
        eng = create_engine(sync_url, pool_pre_ping=True)
        with eng.connect() as conn:
            conn.execute(text("SELECT 1")).scalar()
        print("psycopg connect + SELECT 1: OK")
    except Exception as e:
        print(f"psycopg connect + SELECT 1: FAILED — {e!r}")
        print(
            "Hints: ensure DB password matches server; unset DATABASE_URL if you intend to use DB_*; "
            "check pg_hba.conf for client host auth."
        )
        sys.exit(1)


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(prog="danflow", description="Dan Flow Session Hub")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("db-check", help="Print DB settings (masked) and test PostgreSQL (psycopg, same as migrations)")

    serve = sub.add_parser("serve", help="Start the Hub HTTP server")
    serve.add_argument("--host", default="0.0.0.0", help="Bind address (default: 0.0.0.0)")
    serve.add_argument("--port", type=int, default=None, help="Port (default: 8000 with DB, 7890 without)")
    serve.add_argument("--reload", action="store_true", help="Auto-reload on code changes")

    args = parser.parse_args(argv)

    if args.command is None:
        args = parser.parse_args(["serve"] + (argv or []))

    if args.command == "serve":
        _run_serve(args)
    elif args.command == "db-check":
        _run_db_check()
    else:
        parser.print_help()
        sys.exit(1)


def _run_serve(args):
    import uvicorn
    from .config import settings

    port = args.port or settings.PORT
    uvicorn.run(
        "danflow.app:create_app",
        factory=True,
        host=args.host,
        port=port,
        reload=args.reload,
        log_level="info",
    )
