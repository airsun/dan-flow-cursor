# Tasks — hub-conn-status-strict

- [x] Add OpenSpec proposal/design/spec/tasks (this change)
- [x] Implement `applyConnMode` + `isMgmtHub` + `.conn-reachable` CSS in `session-hub.html`
- [x] Remove misleading `setConnState(true)` from `fetchJson`; reject on `!response.ok`
- [x] Drive status from `poll` + `loadMessages` with explicit `response.ok` and 401/no-token branch
- [x] Sequence initial capabilities → first poll → `setInterval` to avoid caps race
