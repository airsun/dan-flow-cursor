## MODIFIED Requirements

### Requirement: Network resilience
The sync agent SHALL handle network failures using an ONLINE/OFFLINE state machine with minimal resource usage when offline.

#### Scenario: ONLINE normal operation
- **WHEN** the agent is in ONLINE state
- **THEN** it SHALL discover files and push data at the configured poll interval (default 5s), and individual request failures SHALL return immediately (no infinite retry loop)

#### Scenario: Transition to OFFLINE
- **WHEN** 3 consecutive requests fail (network error, timeout, or 5xx response)
- **THEN** the agent SHALL transition to OFFLINE state and log the transition at INFO level

#### Scenario: OFFLINE behavior
- **WHEN** the agent is in OFFLINE state
- **THEN** it SHALL NOT scan files or attempt data pushes, and SHALL only perform lightweight `GET /health` checks at increasing intervals: 30s → 60s → 2min → 5min (ceiling)

#### Scenario: Transition back to ONLINE
- **WHEN** a health check returns HTTP 200 while in OFFLINE state
- **THEN** the agent SHALL transition to ONLINE, perform a full re-handshake, and resume normal file discovery and pushing

#### Scenario: Sleep/wake detection
- **WHEN** the agent detects a time gap exceeding 60 seconds between poll cycles (indicating system sleep/wake)
- **THEN** the agent SHALL immediately attempt a health check regardless of current backoff timer, and if successful, transition to ONLINE with re-handshake

#### Scenario: Hub returns 503 (no DB)
- **WHEN** a sync request returns HTTP 503
- **THEN** the agent SHALL treat it as a transient failure and follow the same OFFLINE transition rules

#### Scenario: Server returns 401
- **WHEN** a sync request returns HTTP 401
- **THEN** the agent SHALL log an authentication error and exit (not retry)

#### Scenario: OFFLINE logging
- **WHEN** the agent is in OFFLINE state
- **THEN** health check attempts SHALL be logged at DEBUG level (not INFO) to minimize log noise

### Requirement: Configuration
The sync agent SHALL be configured via `~/.dan-flow/config.yaml`.

#### Scenario: Minimal configuration
- **WHEN** the config file contains only `server.url` and `server.token`
- **THEN** the agent SHALL use defaults: poll interval 5s, batch size 65536, standard Cursor and Claude base paths

#### Scenario: Custom source paths
- **WHEN** the config specifies custom paths under `sources`
- **THEN** the agent SHALL watch those paths instead of defaults
