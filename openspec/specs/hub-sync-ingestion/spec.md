## Purpose
Define the Hub's DB-backed sync ingestion contract for receiving JSONL data from sync agents, resolving projects, tracking sub-agents, and reporting sync health.

## Requirements

### Requirement: Sync handshake endpoint
The Hub SHALL expose `POST /sync/handshake` for sync agents to reconcile file offsets. This endpoint requires DBStore.

#### Scenario: Known files
- **WHEN** an authenticated sync agent sends a handshake with files the Hub has data for
- **THEN** the Hub SHALL respond with the last acknowledged offset for each file

#### Scenario: Unknown files
- **WHEN** the handshake includes files the Hub has never seen
- **THEN** the Hub SHALL respond with offset 0 for those files

#### Scenario: No DB available
- **WHEN** a sync agent calls `/sync/handshake` on a Hub without DB
- **THEN** the Hub SHALL respond with HTTP 503 Service Unavailable

### Requirement: Sync push endpoint
The Hub SHALL expose `POST /sync/push` for receiving incremental JSONL data. This endpoint requires DBStore.

#### Scenario: Valid push
- **WHEN** an authenticated agent pushes data at the expected offset
- **THEN** the Hub SHALL parse JSONL lines using the shared parser, write to DB (sessions, messages, sync_offsets), and respond with `{ack_offset: <new_offset>}`

#### Scenario: Offset mismatch
- **WHEN** the push offset does not match the Hub's expected offset
- **THEN** the Hub SHALL respond with HTTP 409 including the server's current offset

#### Scenario: Push with project metadata
- **WHEN** the push includes `git_remote` or `project_hint`
- **THEN** the Hub SHALL resolve or create the project record using project identity resolution

#### Scenario: Malformed JSONL in push
- **WHEN** some lines are not valid JSON
- **THEN** the Hub SHALL skip those lines, parse valid ones, and acknowledge the full offset

#### Scenario: No DB available
- **WHEN** a sync agent calls `/sync/push` on a Hub without DB
- **THEN** the Hub SHALL respond with HTTP 503 Service Unavailable

### Requirement: Project identity resolution
The Hub SHALL resolve incoming session data to canonical project records.

#### Scenario: Resolution by git remote
- **WHEN** push includes `git_remote` matching an existing project
- **THEN** the Hub SHALL associate the session with that project

#### Scenario: New project by git remote
- **WHEN** `git_remote` matches no existing project
- **THEN** the Hub SHALL create a new project deriving canonical_name from the remote URL

#### Scenario: Resolution by project hint
- **WHEN** no git remote but `project_hint` matches an existing project's canonical name (case-insensitive)
- **THEN** the Hub SHALL associate with that project

#### Scenario: Resolution by alias
- **WHEN** a `project_aliases` pattern matches the project hint
- **THEN** the Hub SHALL associate with the aliased project

#### Scenario: No match
- **WHEN** no resolution strategy matches
- **THEN** the Hub SHALL create a new project using project_hint as canonical_name

### Requirement: Sub-agent relationship tracking
The Hub SHALL maintain parent-child relationships between sessions during sync ingestion.

#### Scenario: Sub-agent file pushed
- **WHEN** a pushed file is classified as `cursor-sub` or `claude-sub` with a `parent_path`
- **THEN** the Hub SHALL set `parent_session_id` on the session record linking it to the parent

### Requirement: Sync status API
The Hub SHALL expose `GET /sync/status` for monitoring sync health.

#### Scenario: Admin queries sync status
- **WHEN** an admin requests `GET /sync/status`
- **THEN** the Hub SHALL return per-identity stats: files tracked, total bytes synced, last sync time, and stale file indicators
