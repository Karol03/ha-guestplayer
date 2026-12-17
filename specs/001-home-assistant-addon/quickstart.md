# Quickstart Validation Guide

This guide validates the planned add-on behavior without requiring production DNS or a published
Home Assistant repository.

## Prerequisites

- Python 3.12 or newer
- Node.js 22 LTS and npm
- Docker or another local container runtime for add-on packaging checks
- A Home Assistant test instance for ingress and OAuth validation

## Install dependencies

From the repository root:

```powershell
npm ci
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -e .\\backend
```

The root lockfile must install all JavaScript workspace packages. No frontend package may rely on
an undeclared global installation.

## Run focused validation

```powershell
python -m pytest backend\tests
npm run typecheck
npm run test
npm run build
npm run test:e2e
```

Expected results:

- Backend tests pass for HTTP routes, WebSocket sessions, authorization, migrations, restart
  persistence, stale playback revisions, refresh failures, and backup/restore.
- Frontend tests pass for collection browsing, playback controls, loading/error states, responsive
  layouts, admin route guards, and `401`/`403` handling.
- Builds produce separate player and admin bundles.
- End-to-end tests prove the player is reachable through the configured `guestplayer.` route and
  the admin panel is reachable through Home Assistant ingress only.

## Manual acceptance scenarios

1. Configure a valid music source through ingress, refresh the collection, and verify that the
   player can search and start a track.
2. Open the player from two clients, issue a playback command from one, and verify that both
   clients receive the same newer revision.
3. Submit an invalid source configuration and verify that the prior valid configuration remains
   active and the administrator sees an actionable error.
4. Open an admin URL directly through the public player origin and verify that it is unavailable.
5. Access the admin panel through Home Assistant after login as an allowed administrator, then
   repeat with an authenticated but non-allowed user and verify denial.
6. Restart the add-on and verify that configuration and collection data remain available within
   the success target.
7. Disconnect a player during playback, reconnect it, and verify that it reconciles from the
   current server revision before accepting new controls.

Detailed request and WebSocket shapes are defined in [contracts/http-api.md](contracts/http-api.md)
and [contracts/websocket.md](contracts/websocket.md). Persistent entities and transitions are
defined in [data-model.md](data-model.md).
