## ADDED Requirements

### Requirement: Codex source presentation
The Session Hub frontend SHALL present Codex sessions as a first-class source alongside Cursor and Claude Code.

#### Scenario: Codex session badge
- **WHEN** a session has `source: "codex"`
- **THEN** the session card, sidebar item, and conversation header SHALL display a Codex-specific badge label `CDX`

#### Scenario: Codex source filtering
- **WHEN** Codex sessions are present
- **THEN** the Hub SHALL provide a way to include or isolate Codex sessions in source filtering without hiding them under the Claude source

#### Scenario: Codex counts
- **WHEN** the Hub renders tab or source counts
- **THEN** Codex sessions SHALL contribute to an explicit Codex count or to an all-sources count that remains visible

#### Scenario: Codex conversation rendering
- **WHEN** a user opens a Codex session
- **THEN** the conversation view SHALL render user and assistant messages with the same role-based styling as other sources, and compact progress/tool events SHALL use existing muted/progress styling
