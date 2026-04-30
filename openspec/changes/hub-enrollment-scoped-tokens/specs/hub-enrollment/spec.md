## ADDED Requirements

### Requirement: Security invariants

The Hub enrollment and credential subsystem SHALL comply with **[docs/security-invariants.md](../../../../../docs/security-invariants.md)** invariants **I1** (bootstrap / no secrets in logs as ongoing admin channel), **I2** (admin vs sync scope separation), and **I3** (enrollment code TTL, max uses, hash storage, audit, rate limits).

#### Scenario: Design reference

- **WHEN** implementing or reviewing this capability
- **THEN** the team SHALL trace acceptance criteria to I1/I2/I3 and the Bootstrap form table in [docs/security-invariants.md](../../../../../docs/security-invariants.md)

---

### Requirement: Bootstrap form A — web setup wizard

When the Hub has **database configured** and **zero identities** exist (uninitialized), the product SHALL use **Bootstrap form A** as defined in [design.md](../../design.md): **browser setup wizard** as the default human path (not curl-only). The HTTP **bind address** SHALL follow normal `--host` / server configuration; this spec does **not** require loopback-only binding during setup.

#### Scenario: Wizard is default

- **WHEN** a human completes first-time setup
- **THEN** the Hub SHALL offer a **web wizard** (session-hub) to enter a name and receive the admin token exactly once; `POST /api/setup` MAY remain for automation

---

### Requirement: Enrollment code minting

The Hub SHALL allow an **admin-scoped** principal to create enrollment codes with configurable **TTL** and **max_uses**, store only **hash(code)** server-side, and return the **plaintext code exactly once** in the mint response.

#### Scenario: Mint success

- **WHEN** an admin-scoped token calls the mint endpoint with valid `ttl_sec` and `max_uses`
- **THEN** the Hub SHALL persist `code_hash`, `expires_at`, `max_uses`, `uses_count=0`, audit fields (`created_by`, `created_at`, optional `label`), and return the plaintext code once

#### Scenario: Mint forbidden for sync scope

- **WHEN** a sync-scoped token calls the mint endpoint
- **THEN** the Hub SHALL respond with **403** (or **401** if no admin scope)

---

### Requirement: Enrollment consume (enroll)

The Hub SHALL expose an **unauthenticated** (or enrollment-specific) endpoint that accepts a valid enrollment code and optional device metadata, consumes one use (or rejects if exhausted/expired), and returns a **sync-scoped** sub-token **exactly once**.

#### Scenario: Successful enroll

- **WHEN** a client submits a valid, unexpired code with remaining uses
- **THEN** the Hub SHALL increment/decrement usage per I3 semantics, create or bind the device identity as per `design.md`, issue a **sync-scoped** credential, return plaintext sub-token once, and not log the plaintext code or token at INFO

#### Scenario: Expired code

- **WHEN** the code is past `expires_at`
- **THEN** the Hub SHALL reject with a documented error (e.g. **410** / `enrollment_expired`)

#### Scenario: Exhausted uses

- **WHEN** `uses_count >= max_uses`
- **THEN** the Hub SHALL reject enrollment

---

### Requirement: Rate limiting on enroll

The Hub SHALL apply **configurable rate limiting** to the enroll endpoint (per source IP and globally) to reduce brute-force guessing of enrollment codes.

#### Scenario: Burst limit

- **WHEN** enroll attempts from a source exceed the configured threshold within a window
- **THEN** the Hub SHALL temporarily reject or throttle further attempts

---

### Requirement: Scoped credentials

Credentials SHALL carry a **scope** of at least `sync` and `admin`. Sync-scoped credentials MUST NOT authorize admin-only operations (mint enrollment codes, revoke others' credentials, create identities unless explicitly allowed by spec).

#### Scenario: Sync token denied admin route

- **WHEN** a request uses a sync-scoped Bearer token against an admin-only route
- **THEN** the Hub SHALL respond with **403**

#### Scenario: Separation of secrets

- **WHEN** issuing sync and admin credentials
- **THEN** the Hub SHALL use **distinct** stored hashes (no single `token_hash` row claiming dual scope per I2)

---

### Requirement: Credential listing and revocation

An admin-scoped principal SHALL list devices/credentials with **metadata and masked token prefix** only, and SHALL revoke a credential by id so that subsequent sync requests with that token fail per documented SLA.

#### Scenario: No full token in list

- **WHEN** an admin lists credentials
- **THEN** the response SHALL NOT include full plaintext tokens for existing credentials

#### Scenario: Revoke

- **WHEN** an admin revokes credential `id`
- **THEN** the Hub SHALL mark it revoked and reject Bearer matching that credential within the SLA defined in implementation notes

---

### Requirement: Audit trail

The Hub SHALL record audit fields for **mint** (who, when, code id, ttl, max_uses, label) and **enroll** (when, code id, device label if any, resulting credential id).

#### Scenario: Audit queryable

- **WHEN** operators need to investigate access
- **THEN** stored audit data SHALL be sufficient to answer who minted a code and which enroll consumed it (exact storage format implementation-defined)

---

## Notes

- **Admin registration codes** (enroll returns admin-scoped token) are **out of default scope**; if added, require separate threat modeling per I3/I2.
- Bootstrap **first admin** path is selected in `design.md` (forms A–D); this spec does not replace I1.
