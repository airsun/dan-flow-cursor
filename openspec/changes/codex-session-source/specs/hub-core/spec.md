## MODIFIED Requirements

### Requirement: Data source abstraction
The Hub SHALL access session data through a Store protocol with implementations capable of reading local JSONL sources and database-backed sessions.

#### Scenario: Store interface
- **WHEN** the Hub initializes
- **THEN** it SHALL instantiate either MemoryStore or DBStore based on whether database configuration is present, and all routers SHALL use the Store protocol without knowledge of the underlying implementation

#### Scenario: MemoryStore reads local JSONL
- **WHEN** running with MemoryStore
- **THEN** the Hub SHALL poll local JSONL files from `~/.cursor/projects/`, `~/.claude/projects/`, `~/.codex/sessions/`, and `~/.codex/archived_sessions/` at a configurable interval (default 2s), parse them using the shared parser, and maintain session state in memory

#### Scenario: DBStore reads database
- **WHEN** running with DBStore
- **THEN** the Hub SHALL query sessions, messages, and projects from the database tables

#### Scenario: MemoryStore restart
- **WHEN** the Hub restarts while using MemoryStore
- **THEN** all transient state (dismissed sessions, etc.) SHALL be lost and sessions SHALL be rebuilt from JSONL files on next poll

### Requirement: Shared JSONL parser
The Hub SHALL have a single parser module capable of parsing Cursor, Claude Code, and Codex JSONL formats into a unified Message structure.

#### Scenario: Cursor JSONL line
- **WHEN** a JSONL line has `role: "user"` or `role: "assistant"` with Cursor format content
- **THEN** the parser SHALL extract text content, tool use records, and timestamp into a unified Message structure

#### Scenario: Claude Code JSONL line
- **WHEN** a JSONL line has `type: "user"` or `type: "assistant"` with `message.content` as a list of content blocks
- **THEN** the parser SHALL extract text content, tool use blocks, hard input detection, and timestamp into the same unified Message structure

#### Scenario: Codex user-visible message
- **WHEN** a Codex JSONL line has `type: "event_msg"` and payload type `user_message` or `agent_message`
- **THEN** the parser SHALL extract the visible message text, map it to role `user` or `assistant`, and preserve the event timestamp

#### Scenario: Codex tool activity
- **WHEN** a Codex JSONL line represents a tool call, command completion, patch application, or task lifecycle event
- **THEN** the parser SHALL either emit compact `progress`/tool metadata or ignore the event without failing; it SHALL NOT emit full command output as normal assistant text by default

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
