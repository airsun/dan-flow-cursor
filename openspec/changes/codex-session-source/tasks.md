## 1. Parser and Fixtures

- [x] 1.1 Add Codex JSONL parser support for `session_meta`, `event_msg.user_message`, and `event_msg.agent_message`
- [x] 1.2 Add compact handling for selected Codex tool/progress events without emitting full command output as assistant text
- [x] 1.3 Add parser fixtures/tests for Codex visible messages, tool events, malformed lines, and ignored metadata

## 2. Local MemoryStore

- [x] 2.1 Add default Codex source roots to Hub configuration
- [x] 2.2 Discover `~/.codex/sessions/**/*.jsonl` and `~/.codex/archived_sessions/*.jsonl` in MemoryStore
- [x] 2.3 Derive Codex session id, project name, git remote, and last-modified behavior from session metadata/file path
- [x] 2.4 Verify local `danflow serve` shows Codex sessions without regressing Cursor/Claude sessions

## 3. Sync Agent and DB Ingestion

- [x] 3.1 Add Codex source discovery to `agent/danflow_sync.py`
- [x] 3.2 Extract `session_meta.cwd` and `session_meta.git.repository_url` for Codex push metadata
- [x] 3.3 Ensure `/sync/push` accepts `source: "codex"` and persists parsed messages through the existing schema
- [x] 3.4 Add or update tests for Codex sync push, project resolution by git remote, and cwd fallback

## 4. Session Hub UI

- [x] 4.1 Add Codex badge class/text/rail abbreviation
- [x] 4.2 Add Codex source filtering and counts without hiding sessions from the all view
- [x] 4.3 Verify Codex conversation rendering for visible messages and compact progress events

## 5. Documentation and Validation

- [x] 5.1 Update README/config docs with Codex source defaults and custom source examples
- [x] 5.2 Run OpenSpec validation for `codex-session-source`
- [x] 5.3 Run relevant unit/smoke tests after implementation
