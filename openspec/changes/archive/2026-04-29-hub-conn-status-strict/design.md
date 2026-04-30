# Design: Strict Hub connection status

## States

| Mode            | Dot class        | Label       | Meaning |
|-----------------|------------------|-------------|---------|
| `local_ok`      | `conn-local`     | LOCAL       | Non-management hub; session list API returned 2xx. |
| `connected`     | `conn-ok`        | CONNECTED   | Management hub; session list API returned 2xx (authenticated or public per server). |
| `reachable_unauth` | `conn-reachable` | HUB      | Management hub; HTTP 401 on sessions with **no** token stored (server reachable, data gated). |
| `offline`       | `conn-err`       | OFFLINE     | Network error, or non-2xx that is not the “no token” case above. |

## Rules

1. **`fetchJson`**: never updates connection state; rejects on `!response.ok` (callers handle errors).
2. **`poll`**: `fetch('/api/sessions', { headers? })` → if `ok`, parse JSON and render; set `local_ok` vs `connected` via `identityManagement || syncEnabled` from cached capabilities.
3. **401 + management hub + no `localStorage` token**: `reachable_unauth` (do not treat as offline).
4. **Initial load**: `GET /api/capabilities` must be `ok` before trusting caps; on failure set `offline`. Do not set `CONNECTED` from capabilities alone. Start interval polling after first capabilities resolution (success or fail) so `hubCaps` is stable before first session probe when possible.
5. **`loadMessages`**: same `ok` / 401 branching so in-conversation refreshes do not show green on 401.

## First paint / race

Capabilities and first `poll` are sequenced: after capabilities completes, call first `poll`, then `setInterval(poll, 2000)` to avoid one tick with empty `hubCaps` misclassifying management hub as local.
