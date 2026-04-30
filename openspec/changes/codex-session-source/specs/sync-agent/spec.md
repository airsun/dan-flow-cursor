## MODIFIED Requirements

### Requirement: File discovery
The sync agent SHALL discover JSONL session files under configured Cursor, Claude Code, and Codex source roots. The agent SHALL classify each file by source type: `cursor`, `cursor-sub`, `claude`, `claude-sub`, or `codex`.

#### Scenario: Initial scan on startup
- **WHEN** the sync agent starts
- **THEN** it SHALL scan configured source roots for JSONL files and record each file's path, source type, and current size

#### Scenario: Cursor and Claude subagent detection
- **WHEN** a JSONL file exists under a supported `subagents/` subdirectory
- **THEN** the agent SHALL classify it as `cursor-sub` or `claude-sub` and record its parent session path based on directory structure

#### Scenario: Codex session discovery
- **WHEN** Codex sources are enabled
- **THEN** the agent SHALL discover `~/.codex/sessions/**/*.jsonl` and `~/.codex/archived_sessions/*.jsonl` as source `codex`

#### Scenario: New file appears during runtime
- **WHEN** a new JSONL file is created in a watched directory
- **THEN** the agent SHALL detect it within the configured poll interval and add it to the tracked file set with offset 0

### Requirement: Project metadata extraction
The sync agent SHALL extract project metadata for each JSONL file to help the Hub resolve project identity.

#### Scenario: Project has git remote
- **WHEN** the JSONL file belongs to a project directory that contains a `.git` directory with a configured remote
- **THEN** the agent SHALL include the git remote URL in the sync push payload as `git_remote`

#### Scenario: Project without git
- **WHEN** the project directory has no `.git` or no remote configured
- **THEN** the agent SHALL include a `project_hint` derived from the directory name with user-specific prefixes stripped

#### Scenario: Codex session metadata
- **WHEN** a Codex session file contains `session_meta.cwd` or `session_meta.git.repository_url`
- **THEN** the agent SHALL use `session_meta.git.repository_url` as `git_remote` when present and derive `project_hint` from `session_meta.cwd`

### Requirement: Configuration
The sync agent SHALL be configured via `~/.dan-flow/config.yaml`.

#### Scenario: Minimal configuration
- **WHEN** the config file contains only `server.url` and `server.token`
- **THEN** the agent SHALL use defaults: poll interval 5s, batch size 65536, include subagents true, standard Cursor, Claude Code, and Codex base paths

#### Scenario: Custom source paths
- **WHEN** the config specifies custom paths under `sources`
- **THEN** the agent SHALL watch those paths instead of defaults
