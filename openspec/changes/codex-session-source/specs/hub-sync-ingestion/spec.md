## ADDED Requirements

### Requirement: Codex source ingestion
The Hub SHALL accept Codex session pushes using source `codex` and map them into the same session/message/project model used by other sources.

#### Scenario: Codex push
- **WHEN** an authenticated sync agent pushes data with `source: "codex"`
- **THEN** the Hub SHALL parse Codex JSONL lines, persist user-visible messages, and acknowledge offsets using the same append-only sync contract

#### Scenario: Codex project metadata
- **WHEN** a Codex push includes `git_remote` derived from `session_meta.git.repository_url`
- **THEN** the Hub SHALL resolve or create the project using normal git remote project identity rules

#### Scenario: Codex cwd fallback
- **WHEN** a Codex push has no git remote but includes `project_hint` derived from `session_meta.cwd`
- **THEN** the Hub SHALL resolve or create the project using normal project hint and alias rules

#### Scenario: Codex irrelevant events
- **WHEN** a Codex push contains unsupported or irrelevant event types
- **THEN** the Hub SHALL skip those events without rejecting the push
