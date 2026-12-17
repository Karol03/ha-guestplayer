# Quickstart: validation

## Prerequisites
- `cd backend; pip install -e .[test]`; `npm install` at repo root.
- Tests use a fake MA WebSocket server (no real MA needed).

## Automated
```powershell
cd backend; ruff check .; pytest tests -q
cd ..; npx vitest run; npx tsc --noEmit
```
Expected: authorization matrix (6 privileges × allowed/denied), reconnect/backoff, and fan-out tests pass.

## Manual (real MA)
1. Set add-on options `ma_url`, `ma_token`; start the add-on; log shows `connected` with no token text.
2. Create an invitation with only `stop`; open the player: play/pause works; next, volume, queue, search do nothing/empty.
3. Add `queue_visibility`, `queuing`, `queue_operations` invitations: queue shows, add/remove/clear/reorder work.
4. Change playback in MA: player updates within 2 s.
5. Stop MA: status `unavailable`; restart MA: control resumes within 30 s.
6. Clear `ma_token`, restart: status `unconfigured`; all actions no-op, info empty.
7. Revoke the device: next request is a no-op/empty (≤5 s).

Contracts: [addon-options](./contracts/addon-options.md), [player-api](./contracts/player-api.md). Model: [data-model](./data-model.md).
