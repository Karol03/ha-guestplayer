# Implementation Plan: Music Assistant Proxy Backend

**Branch**: `005-music-assistant-proxy` | **Date**: 2026-12-16 | **Spec**: [spec.md](./spec.md)

## Summary

The backend becomes a proxy between the player app and Music Assistant (MA). Add-on options `ma_url` and
`ma_token` configure the MA connection; the backend keeps one authenticated MA WebSocket, forwards commands,
and broadcasts MA state to player apps over the existing `/api/v1/playback/ws`.

Every player request is authorized per action against the invitation privileges of the device access token
(feature 004). Six privileges gate the player:

| Privilege | Allows |
|-----------|--------|
| `stop` | play / pause (and stop) |
| `forward` | previous / next (and seek) |
| `volume` | change volume (and mute) |
| `queuing` | add a track/album/playlist to the queue (and search to find it) |
| `queue_visibility` | see the queue |
| `queue_operations` | remove tracks, clear the queue, reorder tracks |

**Denial semantics (user request)**: when the token is invalid or the privilege is missing, an action is a
no-op and information requests return empty data. This is deliberate and supersedes the "clear error" wording of
spec FR-006/FR-007/SC-007 for authorization failures only; malformed input and MA failures still return errors.
Align spec.md (e.g. via `/speckit-clarify`) before `/speckit-tasks`. The spec assumption "admin panel configures
MA" is superseded by add-on options.

## Technical Context

**Language/Version**: Python 3.12 (backend), TypeScript (Vite player app)

**Primary Dependencies**: FastAPI/Starlette (existing); one new explicit dependency `websockets` (already
installed transitively by `uvicorn[standard]`) as the MA WebSocket client

**Storage**: SQLite via existing `connect()`; additive migration `0005` extends the privilege vocabulary
(`invitation_privileges`) with `queuing`, `queue_visibility`, `queue_operations`. MA state is in memory only.
Options come from `/data/options.json` (Supervisor), exposed as env vars by the add-on run script.

**Testing**: pytest (unit/contract/integration) with a fake MA WebSocket server; Vitest for the player app

**Target Platform**: Home Assistant add-on (Linux container)

**Project Type**: web application (backend + player/admin frontends + add-on packaging)

**Performance Goals**: command effect <1 s (SC-001), MA-originated change visible <2 s (SC-002), reconnect <30 s

**Constraints**: `ma_token` never logged, returned or sent to clients; unauthorized requests never reach MA;
slow clients isolated (bounded per-client queue, drop on overflow)

**Scale/Scope**: one MA server, ≥20 concurrent player apps, one default player target

## Constitution Check

| Principle | Status |
|-----------|--------|
| I. Clear design | PASS: new `services/music_assistant.py` (connection) and `services/ma_proxy.py` (authorized actions + state); `main.py` only wires routes |
| II. Tests | PASS: unit (authorization matrix, reconnect/backoff, message mapping), contract (WS/HTTP), integration (fake MA) |
| III. Safe evolution | PASS with care: existing `stop`/`forward`/`volume` privileges keep meaning; migration additive; existing invitations get no new privileges (queue features opt-in) |
| IV. Quality gates | PASS: ruff, pytest, vitest, tsc |
| V. Simplicity | PASS: one MA connection, one dependency (already present), no persistence of MA data |

Post-design re-check: PASS, no violations.

## Project Structure

### Documentation (this feature)

```text
specs/005-music-assistant-proxy/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── addon-options.md
│   └── player-api.md
└── tasks.md   # created by /speckit-tasks
```

### Source Code (repository root)

```text

├── config.yaml                      # add options/schema: ma_url, ma_token (password)
├── rootfs/etc/services.d/guestplayer/run   # export GUESTPLAYER_MA_URL / _MA_TOKEN via bashio::config
└── README.md                        # document options
backend/
├── app/
│   ├── main.py                      # wire routes, startup/shutdown of MA connection
│   ├── services/music_assistant.py  # MA WS client: auth, request/response, events, backoff
│   ├── services/ma_proxy.py         # privilege check, command mapping, state cache, fan-out
│   ├── services/invitations.py      # accept new privilege names
│   └── auth/session.py              # soft-deny helper (no-op / empty) next to require_player
├── migrations/versions/0005_queue_privileges.py
└── tests/{unit,contract,integration}/
apps/
├── admin/src/components/InvitationGenerator.tsx   # new privilege checkboxes
└── player/src/                                    # hide controls lacking privilege; queue view
```

**Structure Decision**: extend the existing backend/apps/addon layout; no new top-level projects.

## Complexity Tracking

No violations.
