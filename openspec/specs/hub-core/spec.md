## Purpose
Define the unified Dan Flow Hub runtime: package entry point, data source abstraction, shared parsing/state logic, configuration, core APIs, and static frontend serving.

## Requirements

### Requirement: Unified application entry point
The Hub SHALL be a single Python package (`danflow`) installable via pip, with a CLI entry point `danflow serve` that starts the HTTP server.

#### Scenario: Start without DB
- **WHEN** `danflow serve` is run without database configuration
- **THEN** the Hub SHALL start with MemoryStore, reading local JSONL files, and serve the API on the configured port (default 7890)

#### Scenario: Start with DB
- **WHEN** `danflow serve` is run with database configuration (`DATABASE_URL` or `DB_HOST` etc.)
- **THEN** the Hub SHALL start with DBStore, run pending migrations, and serve the full API including sync and identity endpoints on the configured port (default 8000)

#### Scenario: Module execution
- **WHEN** `python -m danflow` is run
- **THEN** it SHALL behave identically to `danflow serve`

### Requirement: Data source abstraction
The Hub SHALL access session data through a Store protocol with two implementations: MemoryStore and DBStore.

#### Scenario: Store interface
- **WHEN** the Hub initializes
- **THEN** it SHALL instantiate either MemoryStore or DBStore based on whether database configuration is present, and all routers SHALL use the Store protocol without knowledge of the underlying implementation

#### Scenario: MemoryStore reads local JSONL
- **WHEN** running with MemoryStore
- **THEN** the Hub SHALL poll local JSONL files from `~/.cursor/projects/` and `~/.claude/projects/` at a configurable interval (default 2s), parse them using the shared parser, and maintain session state in memory

#### Scenario: DBStore reads database
- **WHEN** running with DBStore
- **THEN** the Hub SHALL query sessions, messages, and projects from the database tables

#### Scenario: MemoryStore restart
- **WHEN** the Hub restarts while using MemoryStore
- **THEN** all transient state (dismissed sessions, etc.) SHALL be lost and sessions SHALL be rebuilt from JSONL files on next poll

### Requirement: Shared JSONL parser
The Hub SHALL have a single parser module capable of parsing both Cursor and Claude Code JSONL formats into a unified Message structure.

#### Scenario: Cursor JSONL line
- **WHEN** a JSONL line has `role: "user"` or `role: "assistant"` with Cursor format content
- **THEN** the parser SHALL extract text content, tool use records, and timestamp into a unified Message structure

#### Scenario: Claude Code JSONL line
- **WHEN** a JSONL line has `type: "user"` or `type: "assistant"` with `message.content` as a list of content blocks
- **THEN** the parser SHALL extract text content, tool use blocks, hard input detection, and timestamp into the same unified Message structure

#### Scenario: Tool use extraction
- **WHEN** an assistant message contains tool use content blocks
- **THEN** the parser SHALL record tool name and a summary of tool input (truncated to 200 chars) in the Message record

#### Scenario: Hard input detection
- **WHEN** an assistant message contains a tool use block with name `AskUserQuestion` or `AskQuestion`
- **THEN** the parser SHALL mark the message with `has_hard_input: true` and extract the question text

#### Scenario: Thinking content identification
- **WHEN** a message contains thinking/reasoning content blocks
- **THEN** the parser SHALL mark it as thinking content so it can be rendered with muted styling

#### Scenario: Malformed JSONL line
- **WHEN** a JSONL line is not valid JSON
- **THEN** the parser SHALL skip that line and continue parsing subsequent lines without error

### Requirement: Shared state engine
The Hub SHALL compute session state using a single stateless function shared by both MemoryStore and DBStore.

#### Scenario: Last message from user within active threshold
- **WHEN** the most recent non-thinking message is from the user and the session was updated within 10 minutes
- **THEN** the state engine SHALL return state `executing`

#### Scenario: Assistant message with hard input
- **WHEN** the most recent message is from the assistant with `has_hard_input: true` and the session is within the active threshold
- **THEN** the state engine SHALL return state `waiting_input` with `input_type: hard`

#### Scenario: Assistant message without hard input within soft threshold
- **WHEN** the most recent message is from the assistant without hard input and the session was updated within 3 minutes
- **THEN** the state engine SHALL return state `waiting_input` with `input_type: soft`

#### Scenario: Session inactive
- **WHEN** a session has not been updated within 10 minutes
- **THEN** the state engine SHALL return state `idle`

### Requirement: Configuration
The Hub SHALL be configured via environment variables and/or a config file at `~/.dan-flow/config.yaml`.

#### Scenario: Database configuration via environment
- **WHEN** `DATABASE_URL` or `DB_HOST` environment variables are set
- **THEN** the Hub SHALL use DBStore with those connection parameters

#### Scenario: No database configuration
- **WHEN** no database-related environment variables or config values are present
- **THEN** the Hub SHALL use MemoryStore

#### Scenario: Port configuration
- **WHEN** the `PORT` environment variable is set
- **THEN** the Hub SHALL listen on that port

#### Scenario: JSONL source paths
- **WHEN** `DANFLOW_SOURCES` is configured with custom paths
- **THEN** MemoryStore SHALL scan those paths instead of the defaults

### Requirement: Capabilities API
The Hub SHALL expose `GET /api/capabilities` returning a description of current capabilities, without a mode field.

#### Scenario: Hub without DB
- **WHEN** the Hub is running with MemoryStore
- **THEN** `/api/capabilities` SHALL return `{identity: <self-identity or null>, identityManagement: false, syncEnabled: false, devices: []}`

#### Scenario: Hub with DB and synced devices
- **WHEN** the Hub is running with DBStore and sync data exists from multiple devices
- **THEN** `/api/capabilities` SHALL return `{identity: <authenticated identity>, identityManagement: true, syncEnabled: true, devices: [<device list>]}`

#### Scenario: Hub with DB but no synced data
- **WHEN** the Hub is running with DBStore but no sync data has been received
- **THEN** `/api/capabilities` SHALL return `{identity: <authenticated identity>, identityManagement: true, syncEnabled: true, devices: []}`

### Requirement: Sessions API
The Hub SHALL expose session query endpoints with identical response shapes regardless of Store implementation.

#### Scenario: List sessions
- **WHEN** an authenticated (if auth enabled) request hits `GET /api/sessions`
- **THEN** the Hub SHALL return all sessions with: id, key, source, project, state, inputType, snippet, children, subCount, turns, msgCount, ageSec, active, lastModified, lastUpdatedIso (UTC ISO-8601 with `Z`), and optionally identity and device fields
- **AND** when DBStore is active, each session SHALL include firstSeenIso (UTC ISO-8601 with `Z`) from `sessions.first_seen`
- **AND** each entry in children SHALL include lastUpdatedIso when present for that child session

#### Scenario: Filter by identity
- **WHEN** the request includes `?identity=<name>` and DBStore is active
- **THEN** the Hub SHALL return only sessions belonging to that identity

#### Scenario: Get session detail
- **WHEN** a request hits `GET /api/session/{id}`
- **THEN** the Hub SHALL return the full message list for that session with each message including ts (raw string from ingestion) and tsIso (best-effort normalized UTC ISO-8601 with `Z`, or JSON null if unparseable)
- **AND** message ordering for clients SHALL remain defined by server-side seq, not by ts or tsIso
- **AND** the response SHALL include lastUpdatedIso for the session
- **AND** when DBStore is active, the response SHALL include firstSeenIso for the session

#### Scenario: List projects
- **WHEN** a request hits `GET /api/projects`
- **THEN** the Hub SHALL return all projects with session counts and last activity

#### Scenario: Dismiss session
- **WHEN** a request hits `POST /api/dismiss/{key}`
- **THEN** the Hub SHALL mark that session as dismissed (in-memory for MemoryStore, DB-persisted for DBStore)

### Requirement: Static file serving
The Hub SHALL serve the frontend HTML file directly without requiring a separate Nginx layer.

#### Scenario: Root path
- **WHEN** a browser requests `/`
- **THEN** the Hub SHALL serve `session-hub.html`

#### Scenario: HTML file location
- **WHEN** the Hub starts
- **THEN** it SHALL look for `session-hub.html` at the configured path (default: package-relative or `STATIC_HTML_PATH` env var)
