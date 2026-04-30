# session-hub-ui — Connection indicator

## Requirement: HTTP-aware connection status

The Session Hub footer SHALL reflect reachability and usability of session data APIs using HTTP status, not merely resolved `fetch` promises.

#### Scenario: Local hub session list success
- **WHEN** capabilities indicate the hub is not in management mode (`identityManagement` and `syncEnabled` both absent/false)
- **AND** `GET /api/sessions` returns a 2xx response
- **THEN** the footer SHALL show LOCAL with the local-style indicator

#### Scenario: Management hub session list success
- **WHEN** capabilities indicate management mode (`identityManagement` or `syncEnabled` true)
- **AND** `GET /api/sessions` returns a 2xx response with the current request headers
- **THEN** the footer SHALL show CONNECTED with the success-style indicator

#### Scenario: Management hub reachable but unauthenticated
- **WHEN** capabilities indicate management mode
- **AND** no Dan Flow token is stored for the browser
- **AND** `GET /api/sessions` returns 401
- **THEN** the footer SHALL show HUB with a distinct reachable-but-unauthenticated indicator (not CONNECTED, not OFFLINE)

#### Scenario: Session API failure
- **WHEN** `GET /api/sessions` fails due to network error or returns a non-2xx status other than the unauthenticated management-hub case above
- **THEN** the footer SHALL show OFFLINE with the error-style indicator

#### Scenario: Capabilities unreachable
- **WHEN** `GET /api/capabilities` is not 2xx or network fails
- **THEN** the footer SHALL show OFFLINE until a later successful session list probe recovers state

#### Scenario: JSON helpers do not imply connectivity
- **WHEN** the UI calls `fetchJson` for admin, setup, or other endpoints
- **THEN** those calls SHALL NOT set the footer to CONNECTED solely because `fetch` resolved

#### Scenario: Conversation refresh
- **WHEN** the user is viewing a session and `GET /api/session/{id}` is requested
- **THEN** the same HTTP-aware rules SHALL apply to the footer state as for the session list (2xx → connected/local_ok; management 401 without token → HUB; otherwise OFFLINE on failure)
