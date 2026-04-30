## MODIFIED Requirements

### Requirement: Capabilities-driven UI (replaces mode-based branching)
The frontend SHALL render UI elements based on the presence of fields in the `/api/capabilities` response, not based on a `mode` field.

#### Scenario: Identity available
- **WHEN** `/api/capabilities` returns a non-null `identity` field
- **THEN** the frontend SHALL display the identity call sign in the header area

#### Scenario: No identity
- **WHEN** `/api/capabilities` returns `identity: null`
- **THEN** the frontend SHALL not display any identity-related UI elements

#### Scenario: Identity management available
- **WHEN** `identityManagement` is `true` in capabilities
- **THEN** the frontend SHALL enable admin panel access, token entry flow, and identity filter dropdown

#### Scenario: Multiple devices
- **WHEN** `devices` array contains more than one entry
- **THEN** the frontend SHALL show device/identity filter controls

#### Scenario: No devices
- **WHEN** `devices` array is empty
- **THEN** the frontend SHALL not show device filter controls

#### Scenario: Sync enabled
- **WHEN** `syncEnabled` is `true`
- **THEN** the frontend SHALL show sync health indicators in the admin panel (if accessible)

### Requirement: Connection status display
The frontend SHALL display connection status based on API reachability, not mode.

#### Scenario: API reachable
- **WHEN** the capabilities API responds successfully
- **THEN** the frontend SHALL show a green connection indicator with appropriate label

#### Scenario: API unreachable
- **WHEN** the capabilities API fails
- **THEN** the frontend SHALL show a red connection indicator labeled "OFFLINE"

#### Scenario: API reachable then lost
- **WHEN** polling succeeds and then fails
- **THEN** the connection indicator SHALL change to red with "DISCONNECTED"

### Requirement: Progressive enhancement for session cards
Session cards SHALL display optional fields when present, without conditional mode checks.

#### Scenario: Session has identity
- **WHEN** a session object includes an `identity` field with a `callSign`
- **THEN** the card SHALL show the call sign emoji as a badge

#### Scenario: Session without identity
- **WHEN** a session object has no `identity` field
- **THEN** the card SHALL render without identity badge (no empty space or broken layout)

### Requirement: Auth flow (when identityManagement is active)
The frontend SHALL handle token-based authentication when identity management is enabled.

#### Scenario: No token in localStorage with identityManagement active
- **WHEN** the Hub responds with `identityManagement: true` and no token is stored
- **THEN** the frontend SHALL check setup status and show either setup flow or token input

#### Scenario: Token in localStorage
- **WHEN** a token exists in localStorage
- **THEN** the frontend SHALL include it as `Authorization: Bearer <token>` on all API requests

#### Scenario: 401 response
- **WHEN** an API request returns 401
- **THEN** the frontend SHALL show the token input overlay
