# Quickstart: Validation

## Prerequisites
- `npm install` at repo root; backend deps installed.

## Automated
- `npx vitest run apps/player` — section order, privilege gating (no `queuing` → no search box; no `queue_visibility` → no queue), offline disabling.
- `npx playwright test e2e/player` — 320×568, 390×844, and landscape viewports: no horizontal overflow, controls visible.
- `pytest backend/tests/contract/test_player_queue_search.py backend/tests/contract/test_player_state.py` — backend privilege filtering.
- `npx tsc --noEmit` and `npx prettier --check apps/player`.

## Manual
1. Open the app with a full-privilege invitation: confirm order artist/title → progress → prev/play-stop/next → volume → search box → queue.
2. Redeem an invitation without `queuing`: search box is absent.
3. Redeem one without `queue_visibility`: queue is absent.
4. Search, press Add: track appears in the queue within 3 s.
5. Rotate device and toggle airplane mode: layout adapts; offline message shows and recovers.

See [contracts/ui-contract.md](./contracts/ui-contract.md) and [data-model.md](./data-model.md).
