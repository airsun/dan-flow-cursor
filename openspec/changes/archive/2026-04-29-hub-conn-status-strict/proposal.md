# Proposal: Strict Hub connection status (Session Hub)

## Problem

The footer `CONNECTED` / `OFFLINE` indicator treated any resolved `fetch()` as success, ignoring HTTP status. On a **management Hub** (DB + identities), `GET /api/sessions` returns **401** without a valid Bearer token, but the UI still showed **CONNECTED** after `GET /api/capabilities` (which always returns 200). That misrepresents whether the management Hub is actually usable for session data.

## Intent

- **Local Hub** (no `identityManagement`): show **LOCAL** when `GET /api/sessions` returns **2xx**; **OFFLINE** on network failure or non-2xx.
- **Management Hub**: show **CONNECTED** only when `GET /api/sessions` returns **2xx** with current auth (or when the API is open per server rules). If the process is up but token is missing and the API returns **401**, show **HUB** (reachable, not authenticated)—not **CONNECTED** and not a false **OFFLINE** for “server down”.
- All JSON `fetch` helpers used for data must **not** flip connection state unless they are the canonical session probe; connection state is driven by **`/api/sessions`** (and session detail when inside a conversation) with **`response.ok`**.

## Scope

- Frontend: `session-hub.html` (connection UI + `fetchJson` + `poll` + `loadMessages` + initial capabilities load).
- Docs: this change + delta spec under `specs/`.

## Non-goals

- New backend endpoints (optional future: dedicated `GET /api/hub-status`).
- Changing auth rules on the server.
