## Context

The current Hub pipeline is source-oriented but hard-coded around Cursor and Claude Code:

- MemoryStore discovers local JSONL under `~/.cursor/projects/` and `~/.claude/projects/`.
- Sync Agent discovers the same sources and pushes append-only bytes to `/sync/push`.
- The parser dispatches by source prefix: Cursor format or Claude format.
- Session Hub renders source badges/tabs for Cursor and Claude only.

Codex stores session transcripts under `~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl` and archived transcripts under `~/.codex/archived_sessions/rollout-*.jsonl`. Each file begins with `session_meta` containing `id`, `cwd`, `originator`, and often `git.repository_url`; user-visible messages are available as `event_msg` payloads (`user_message`, `agent_message`). Lower-level `response_item` records include reasoning, function calls, and function outputs.

## Goals / Non-Goals

**Goals:**

- Make Codex conversations visible in both local MemoryStore mode and DB-backed sync mode.
- Use Codex `session_meta` for stable session id, project hint, and git remote extraction.
- Keep the first user experience readable by prioritizing user-visible conversation messages.
- Represent tool activity compactly enough to preserve useful context without overwhelming Hub views.

**Non-Goals:**

- No new database tables for Codex-specific events.
- No reconstruction of hidden/encrypted reasoning.
- No full-fidelity terminal replay for command output in this change.
- No changes to enrollment/scoped credential behavior.

## Decisions

### D1. Use `event_msg` as the conversation spine

Parse `event_msg.user_message` as `role=user` and `event_msg.agent_message` as `role=assistant`. This matches what the user saw in the conversation and avoids duplicating system/developer context from `response_item.message`.

Alternative considered: parse `response_item.message` for all roles. Rejected for the first implementation because it includes developer/system payloads and duplicates visible user/assistant messages in observed session files.

### D2. Treat Codex tool events as compact progress metadata

Parse selected tool events (`exec_command_end`, `patch_apply_end`, and response-item function calls) into `progress` messages or tool metadata summaries. Do not store full command output as normal assistant text by default.

Alternative considered: ingest every tool output as a full message. Rejected because command outputs are often large and would bury the conversation signal.

### D3. Project identity comes from `session_meta`

For Codex files, prefer `session_meta.git.repository_url` as `git_remote` and use `session_meta.cwd` as the project directory/hint. If no git metadata is present, derive a project hint from the `cwd` basename, following existing normalization.

Alternative considered: infer project from the dated session path. Rejected because `~/.codex/sessions/YYYY/MM/DD/` carries no project identity.

### D4. Source identity is `codex`

Use a single source value, `codex`, for Codex Desktop/CLI sessions. Sub-agent classification is out of scope until Codex exposes a stable child-session relation in the transcript format.

## Risks / Trade-offs

- Codex transcript format may evolve -> keep parsing defensive and ignore unknown event types.
- Large historical imports may be heavy -> continue append-only offset handling and avoid full tool output ingestion.
- Some sessions may lack `session_meta.git` -> fallback to `cwd` and existing project resolver aliases.
- The Hub currently has source tabs tuned for two sources -> add Codex without making source filtering block future generic source handling.

## Migration Plan

1. Add parser/discovery support while preserving existing Cursor/Claude behavior.
2. Validate local MemoryStore mode with recent `~/.codex/sessions` data.
3. Validate sync mode by pushing a small Codex fixture and checking project/session/message records.
4. Update UI source badges and filtering.
5. Keep historical sessions importable by normal offset sync; no database migration required.
