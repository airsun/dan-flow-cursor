## 1. Package scaffold and shared core

- [x] 1.1 Create `danflow/` package structure with `__init__.py`, `__main__.py`, `cli.py` [backend] [simple]
- [x] 1.2 Create `pyproject.toml` with dependencies (FastAPI, uvicorn, SQLAlchemy, asyncpg, alembic, pydantic-settings) and `danflow` CLI entry point [backend] [simple]
- [x] 1.3 Extract shared parser module (`danflow/parser.py`) by merging parsing logic from `session-hub.py` and `server/app/services/parser.py` [backend] [medium]
- [x] 1.4 Extract shared state engine (`danflow/state_engine.py`) by merging `_session_state` from `session-hub.py` and `server/app/services/state_engine.py` [backend] [medium]
- [x] 1.5 Create `danflow/config.py` — unified settings (DB optional, identity, port, JSONL source paths, static HTML path) [backend] [simple]

## 2. Store abstraction

- [x] 2.1 Define Store protocol in `danflow/store/protocol.py` (get_sessions, get_session_detail, get_projects, dismiss_session) [backend] [simple]
- [x] 2.2 Implement MemoryStore (`danflow/store/memory.py`) — JSONL polling thread + in-memory session state, porting logic from `session-hub.py` [backend] [complex]
- [x] 2.3 Implement DBStore (`danflow/store/db.py`) — SQLAlchemy queries for sessions, messages, projects, porting from `server/app/routers/sessions.py` [backend] [complex]
- [x] 2.4 Create store factory: select MemoryStore or DBStore based on config at startup [backend] [simple]

## 3. Database layer

- [x] 3.1 Move ORM models to `danflow/models.py` (Identity, Project, ProjectAlias, Session, Message, SyncOffset) [backend] [simple]
- [x] 3.2 Move Alembic config and migrations to `danflow/migrations/` [backend] [simple]
- [x] 3.3 Create `danflow/database.py` — engine, session factory, auto-migrate on startup [backend] [simple]

## 4. API routers

- [x] 4.1 Create `danflow/routers/capabilities.py` — field-based capabilities response (no mode field), reading from config + store [backend] [simple]
- [x] 4.2 Create `danflow/routers/sessions.py` — GET /api/sessions, GET /api/session/{id}, GET /api/projects, POST /api/dismiss/{key}, all via Store protocol [backend] [medium]
- [x] 4.3 Create `danflow/routers/health.py` — GET /health [backend] [simple]
- [x] 4.4 Create `danflow/routers/sync.py` — POST /sync/handshake, POST /sync/push, GET /sync/status; 503 when no DB [backend] [medium] [depends:2.3]
- [x] 4.5 Create `danflow/routers/identities.py` — identity CRUD, setup flow, call sign generation; requires DB [backend] [medium] [depends:3.1]
- [x] 4.6 Create `danflow/auth.py` — conditional token auth middleware (active only when DB + identities exist) [backend] [medium]

## 5. Application assembly

- [x] 5.1 Create `danflow/app.py` — FastAPI app factory: register routers, conditional DB init, static file serving for session-hub.html [backend] [medium]
- [x] 5.2 Create `danflow/cli.py` — `danflow serve` command with port/host/reload options via uvicorn [backend] [simple]
- [x] 5.3 Wire `__main__.py` to cli entry point [backend] [simple]

## 6. Sync agent offline strategy

- [x] 6.1 Refactor `SyncClient.request()` — remove infinite retry loop, return None on failure [backend] [simple]
- [x] 6.2 Implement ONLINE/OFFLINE state machine in `SyncAgent` — 3 consecutive failures → OFFLINE, health check → ONLINE [backend] [medium]
- [x] 6.3 Implement OFFLINE behavior — skip file scan, health-only probes at escalating intervals (30s→5min ceiling) [backend] [simple]
- [x] 6.4 Implement sleep/wake detection — time gap >60s triggers immediate health check [backend] [simple]
- [x] 6.5 Handle 503 response from Hub (no DB) — treat as transient failure, follow OFFLINE rules [backend] [simple]

## 7. Frontend adaptation

- [x] 7.1 Remove all `mode === 'server'` and `mode === 'local'` branches from `session-hub.html` [frontend] [medium]
- [x] 7.2 Replace with field-presence checks: `identity`, `identityManagement`, `syncEnabled`, `devices` [frontend] [medium]
- [x] 7.3 Update connection status display — label based on API reachability, not mode [frontend] [simple]
- [x] 7.4 Update auth flow — trigger on `identityManagement: true`, not `mode === 'server'` [frontend] [simple]

## 8. Docker and deployment

- [x] 8.1 Root `Dockerfile` — install `danflow` package, run `danflow serve` [backend] [simple]
- [x] 8.2 Root `docker-compose.yml` — pass DB / LLM env vars to `danflow` [backend] [simple]
- [x] 8.3 Update README.md — new install/run instructions for local and Docker [simple]

## 9. Validation and cleanup

- [x] 9.1 Verify: `danflow serve` (no DB) feature-parity with current `session-hub.py` [backend] [medium]
- [ ] 9.2 Verify: `danflow serve` (with DB) + Docker feature-parity with current `server/app` [backend] [medium]
- [x] 9.3 Deprecate `session-hub.py` — add deprecation notice, keep for reference [simple]
- [x] 9.4 Remove `server/app/` — old FastAPI code superseded by `danflow/` [simple]
