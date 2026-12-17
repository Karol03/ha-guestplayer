# Implementation Plan: Device Access Token

**Branch**: `004-device-access-token` | **Date**: 2026-12-16 | **Spec**: [spec.md](./spec.md)

## Summary

The player becomes unavailable (generic 404 page) to anyone without a valid access token. Opening
`/invitation?token=<invitation token>` redeems the invitation: if it is active, within its start/end dates and
below its usage limit, the backend registers a device (named from the `User-Agent` header), generates a
64-byte CSPRNG access token, stores its SHA-256 hash with the device, sets the token in a
`HttpOnly; Secure; SameSite=Strict` cookie, and redirects to the player. Every player page load, HTTP
action and WebSocket connection re-verifies the cookie token against the database (device active, invitation
active and not ended) and enforces the invitation's privileges.

**Reconciliation with spec.md**: this request supersedes parts of the draft spec — redemption is a browser
navigation (GET) rather than an API call with a guest-supplied name; the device name comes from `User-Agent`
(sanitized, max 64 chars); the token is delivered in a cookie, not a response body; the token is 64 bytes
(spec minimum 32). Align FR-001, FR-003, FR-011 and User Story 1 (e.g. via `/speckit-clarify`) before generating tasks.

## Technical Context

**Language/Version**: Python 3.12 (backend), TypeScript (Vite player app)

**Primary Dependencies**: FastAPI, Starlette, stdlib `secrets`/`hashlib`/`sqlite3` (no new dependencies)

**Storage**: SQLite via existing `connect()`; new migration `0004`

**Testing**: pytest (unit/contract/integration), Vitest, Playwright e2e

**Target Platform**: Home Assistant add-on (Linux container); HTTPS required for `Secure` cookie (localhost exempt)

**Project Type**: web application (backend + player/admin frontends)

**Performance Goals**: one indexed SQLite lookup per request; revocation effective ≤ 5 s (SC-004) via no caching

**Constraints**: secrets never stored in plaintext or logged; generic failure responses

**Scale/Scope**: ≤16 uses per invitation, handful of devices

## Constitution Check

| Principle | Status |
|-----------|--------|
| I. Clear design | PASS — `services/access_tokens.py` and `auth/session.py` own token logic; `main.py` only wires |
| II. Tests | PASS — unit, contract, concurrency and revocation tests planned (see quickstart) |
| III. Safe evolution | PASS with care — legacy `X-Device-Key`/`X-HA-User` player auth and `/devices/authorize` are replaced; migration is additive; existing tests/docs updated in same change |
| IV. Quality gates | PASS — ruff, pytest, vitest, tsc |
| V. Simplicity | PASS — no new deps, no refresh/renewal |

Post-design re-check: PASS, no violations.

## Project Structure

### Documentation (this feature)

```text
specs/004-device-access-token/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/access-token.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── api/v1/invitation.py          # NEW: GET /invitation redemption + cookie
│   ├── auth/session.py               # cookie verification, privilege check
│   ├── services/access_tokens.py     # NEW: generate/hash/verify/redeem (atomic), rate limit
│   ├── services/invitations.py       # retire authorize_device / require_device_access
│   └── main.py                       # require_player -> token verification; gated player static
├── migrations/versions/0004_device_access_tokens.py
└── tests/{unit,contract,integration}/
apps/player/src/services/             # drop device-key header; use same-origin cookie
e2e/player/                           # no-token 404, redeem, revoke journeys
```

**Structure Decision**: extend the existing backend + apps layout; no new projects.

## Complexity Tracking

No violations.
