## Why

Dan Flow currently sees Cursor and Claude Code sessions, but Codex Desktop/CLI conversations live in a separate `~/.codex` history. This leaves a growing part of the user's work invisible to the Hub, especially implementation and OpenSpec maintenance sessions now happening through Codex.

Codex already writes structured JSONL session files with project metadata, user-visible messages, and tool events. Adding it as a first-class source completes the local/remote session picture without introducing a new storage format.

## What Changes

- Add `codex` as a supported session source alongside `cursor`, `cursor-sub`, `claude`, and `claude-sub`.
- Parse Codex JSONL from `~/.codex/sessions/**/rollout-*.jsonl` and `~/.codex/archived_sessions/rollout-*.jsonl`.
- Treat `event_msg.user_message` and `event_msg.agent_message` as the default conversation spine.
- Preserve Codex tool activity as optional progress/tool metadata without flooding the conversation with full command output in the first implementation.
- Use `session_meta.cwd` and `session_meta.git.repository_url` for project identity resolution.
- Show Codex sessions in Session Hub with a `CDX` badge and source filtering/counts.
- Keep enrollment/scoped-token work separate; this change only expands session ingestion and presentation.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `hub-core`: Add Codex JSONL parsing and local MemoryStore discovery as a supported source.
- `sync-agent`: Discover and upload Codex session JSONL files with project metadata.
- `hub-sync-ingestion`: Accept `codex` source pushes and use Codex session metadata for project resolution.
- `session-hub-web`: Render and filter Codex sessions as a first-class source.

## Impact

- Code: `danflow/parser.py`, `danflow/store/memory.py`, `danflow/config.py`, `agent/danflow_sync.py`, `session-hub.html`.
- Specs: updates existing source, parser, sync, and frontend requirements.
- Data model: no schema change expected; existing `source`, `file_path`, `messages`, and project fields can represent Codex sessions.
- Privacy/performance: Codex JSONL may include tool outputs and prior instructions; first implementation should default to user-visible messages plus compact tool summaries.
