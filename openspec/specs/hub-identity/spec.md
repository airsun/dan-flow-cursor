## Purpose
Define Hub identity behavior, including local self-identity, database-backed identity management, token authentication, call signs, and admin operations.

## Requirements

### Requirement: Self-identity from local config
The Hub SHALL support a self-identity defined in local configuration, independent of any database or management Hub.

#### Scenario: Identity in config file
- **WHEN** `~/.dan-flow/config.yaml` contains an `identity` section with `name` and `callSign`
- **THEN** the Hub SHALL use these values as its self-identity, returned in `/api/capabilities` and available to the frontend

#### Scenario: No identity configured
- **WHEN** no identity is configured locally and no DB is present
- **THEN** `/api/capabilities` SHALL return `identity: null` and the frontend SHALL function without identity features

#### Scenario: Self-identity with DB
- **WHEN** the Hub has both a local config identity and a DB with authenticated identity
- **THEN** the authenticated identity from the DB token SHALL take precedence over the local config identity

### Requirement: Identity management
The Hub SHALL provide identity CRUD operations when a database is available.

#### Scenario: First-access setup
- **WHEN** a browser accesses the Hub with DB and zero identities exist
- **THEN** the Hub SHALL serve a setup flow: user enters a name, Hub creates the identity with `is_admin: true`, generates a token, generates call sign suggestions, and displays the token exactly once

#### Scenario: System already initialized
- **WHEN** at least one identity exists in the DB
- **THEN** the Hub SHALL require a valid token to access protected endpoints

#### Scenario: Token format
- **WHEN** a new identity is created
- **THEN** the Hub SHALL generate a token in format `df_` + 40 cryptographically random characters, store only the SHA-256 hash, and return plaintext exactly once

### Requirement: Token authentication
Protected API endpoints SHALL require a valid token when identity management is active (DB with identities).

#### Scenario: Valid Bearer token
- **WHEN** a request includes `Authorization: Bearer df_xxx` matching an enabled identity's hash
- **THEN** the request SHALL be authenticated with that identity attached to context

#### Scenario: No token and auth is active
- **WHEN** a request to a protected endpoint lacks a token and identity management is active
- **THEN** the Hub SHALL respond with HTTP 401

#### Scenario: Disabled identity
- **WHEN** a token belongs to a disabled identity
- **THEN** the Hub SHALL respond with HTTP 403

#### Scenario: No auth required
- **WHEN** the Hub has no DB or DB has no identities
- **THEN** all API endpoints SHALL be accessible without authentication

### Requirement: Call sign generation
The Hub SHALL generate call signs with perceptible association to the identity name.

#### Scenario: LLM-generated suggestions
- **WHEN** a new identity is created and an OpenAI-compatible LLM is configured (`DANFLOW_LLM_API_KEY` set, optional `DANFLOW_LLM_BASE_URL` / `DANFLOW_LLM_MODEL`)
- **THEN** the Hub SHALL POST to `{base}/chat/completions` with `Authorization: Bearer` and generate 3 call sign suggestions (emoji + 1-3 English words, max 30 chars) associatively linked to the name

#### Scenario: Call sign selection
- **WHEN** suggestions are presented
- **THEN** the user SHALL be able to select one, request a new batch, or enter a custom call sign

#### Scenario: LLM unavailable
- **WHEN** the LLM API key is not configured or the API call fails
- **THEN** the Hub SHALL fall back to a deterministic hash-based selection from a built-in word list

### Requirement: Admin operations
Admin identities SHALL be able to manage other identities.

#### Scenario: Create identity
- **WHEN** an admin requests `POST /api/identities` with a name
- **THEN** the Hub SHALL create the identity, generate a token, generate call sign suggestions, and return them

#### Scenario: Disable identity
- **WHEN** an admin requests `POST /api/identities/{id}/disable`
- **THEN** the Hub SHALL set `enabled: false`, immediately invalidating that identity's token

#### Scenario: Enable identity
- **WHEN** an admin requests `POST /api/identities/{id}/enable`
- **THEN** the Hub SHALL set `enabled: true`

#### Scenario: Admin self-protection
- **WHEN** an admin attempts to disable their own identity
- **THEN** the Hub SHALL reject with HTTP 400

#### Scenario: List identities
- **WHEN** an admin requests `GET /api/identities`
- **THEN** the Hub SHALL return all identities with: name, call sign, is_admin, enabled, created_at, last sync time, files tracked count

### Requirement: Identity name uniqueness
Identity names SHALL be unique (case-insensitive).

#### Scenario: Duplicate name
- **WHEN** creation is attempted with an existing name (case-insensitive)
- **THEN** the Hub SHALL reject with HTTP 409 and suggest alternatives

#### Scenario: Non-admin permissions
- **WHEN** a non-admin identity attempts admin actions
- **THEN** the Hub SHALL respond with HTTP 403
