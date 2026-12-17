# Implementation Plan: Home Assistant Music Player Add-on

**Branch**: `001-home-assistant-addon` | **Date**: 2026-12-16 | **Spec**: [spec.md](./spec.md)

## Summary

Build a Home Assistant add-on with one FastAPI backend and two independently built web
frontends: a mobile-first music player served through the `guestplayer.` subdomain and an
administrator panel served only through Home Assistant Supervisor ingress after login. Both
frontend applications are currently empty and will be created from scratch. The backend owns
authentication boundaries, music collection data, configuration, playback state, health
reporting, and event history. SQLite provides persistent local storage, while WebSockets
propagate revisioned playback snapshots to connected clients.

## Technical Context

**Language/Version**: Python 3.12+; TypeScript 5.x; Node.js 22 LTS

**Primary Dependencies**: FastAPI, Pydantic, SQLAlchemy, Alembic, pytest, HTTPX, Vite, React,
React Router, Vitest, React Testing Library, Playwright, npm workspaces

**Storage**: SQLite in the persistent Home Assistant add-on data directory, configured with WAL,
foreign keys, a finite busy timeout, and versioned Alembic migrations

**Testing**: pytest and FastAPI TestClient/HTTPX for backend HTTP and WebSocket contracts; Vitest
and React Testing Library for frontend behavior; Playwright for end-to-end guest/admin journeys;
separate TypeScript type-checking and production builds

**Target Platform**: Linux-based Home Assistant add-on on supported Home Assistant architectures;
mobile browsers at 320 CSS pixels and above; desktop browsers for administration

**Project Type**: Home Assistant add-on containing a web service and two web applications

**Performance Goals**: At least 95% of playback commands update connected clients within 2 seconds;
support at least 10 simultaneous clients; collection browsing and search remain responsive for
the expected household library

**Constraints**: Admin UI MUST be reachable only through Home Assistant ingress after login;
admin authorization MUST be enforced by the backend and fail closed; the mobile UI MUST be routed
through `guestplayer.` without exposing admin paths; secrets MUST remain server-side; the add-on
must persist data under `/data`; all JavaScript packages MUST be declared and installed from the
workspace lockfile; vanilla CSS is required instead of a UI framework

**Scale/Scope**: One configured music source, one backend process/worker, two frontends, at least
10 connected clients, and the entities and flows defined in the feature specification

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

* **Clear, Maintainable Design**: PASS — backend, player, admin, and shared contract concerns have
  explicit boundaries.
* **Correctness Through Tests**: PASS — HTTP, WebSocket, authorization, persistence, migration,
  frontend, and end-to-end tests are part of the design.
* **Safe Evolution**: PASS — versioned database migrations and revisioned playback state preserve
  compatibility and detect stale updates.
* **Quality Gates**: PASS — the quickstart defines formatting, type-checking, build, and test
  validation.
* **Simplicity and Documentation**: PASS — one backend, one local database, two focused clients,
  and no additional UI framework are required.
* **Quality Standards**: PASS — validation is deterministic; errors and unauthorized operations are
  surfaced explicitly.
* **Development Workflow**: PASS — work is split into reviewable backend, frontend, packaging, and
  contract deliverables.

## Project Structure

### Documentation (this feature)

```text
specs/001-home-assistant-addon/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── http-api.md
│   └── websocket.md
└── tasks.md
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── api/
│   ├── auth/
│   ├── db/
│   ├── models/
│   ├── services/
│   └── main.py
├── migrations/
├── tests/
│   ├── contract/
│   ├── integration/
│   └── unit/
└── pyproject.toml

apps/
├── player/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   └── services/
│   └── package.json
└── admin/
    ├── src/
    │   ├── components/
    │   ├── pages/
    │   └── services/
    └── package.json

packages/
└── shared/
    ├── src/
    └── package.json


├── config.yaml
├── Dockerfile
├── repository.yaml
└── rootfs/

e2e/
├── player/
└── admin/

package.json
package-lock.json
```

**Structure Decision**: Use a monorepo with separately built `apps/player` and `apps/admin`, a
small `packages/shared` contract/types package, and a `backend` Python service. The `addon`
directory contains Home Assistant packaging and runtime configuration. The player production
bundle is routed to `guestplayer.`; the admin bundle is served through ingress. The backend is
the only owner of persistence and authorization decisions. The repository currently contains
planning artifacts only; `apps/player` and `apps/admin` are new applications with no existing
implementation to preserve.

## Post-Design Constitution Check

* **Clear, Maintainable Design**: PASS — data ownership, listener boundaries, API contracts, and
  frontend responsibilities are explicit.
* **Correctness Through Tests**: PASS — the quickstart covers stale revisions, authorization,
  migrations, persistence, reconnects, and both frontend journeys.
* **Safe Evolution**: PASS — API versioning, Alembic migrations, and revisioned WebSocket
  snapshots define compatibility points.
* **Quality Gates**: PASS — installation, type-checking, unit/integration tests, builds, and
  end-to-end checks are documented.
* **Simplicity and Documentation**: PASS — research records alternatives and the design avoids
  unnecessary workers, services, and UI frameworks.
* **Quality Standards**: PASS — secrets are excluded from client contracts and admin access is
  denied by default.
* **Development Workflow**: PASS — the plan produces independently reviewable backend, frontend,
  packaging, and contract work.

## Complexity Tracking

No constitution violations. The two frontend applications are required to maintain the requested
mobile-player and ingress-only administrator boundaries.
