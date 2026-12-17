# Research: Mobile Music Player App

## Layout order
- **Decision**: Single column: artist/title → progress → prev / play-stop / next → volume → search-add (if `queuing`) → queue (if `queue_visibility`).
- **Rationale**: Matches the requested order; controls stay in thumb reach at the top, lists scroll below.
- **Alternatives**: Tabs for queue (rejected: extra taps, not requested); bottom-fixed controls (rejected: conflicts with requested top-down order).

## Privilege gating
- **Decision**: Hide sections client-side from `GET /session` privileges; rely on backend enforcement (`ma_proxy`: queue empty without `queue_visibility`; `search`/`add_to_queue` need `queuing`).
- **Rationale**: Backend is the security boundary; UI hiding is UX only. No backend change needed.
- **Alternatives**: Render disabled sections (rejected: requirement says they do not appear).

## Play/stop button
- **Decision**: One toggle button. Playing → "Stop" (`stop` action, requires `stop`); otherwise → "Play" (`play`). Pause/mute/clear buttons dropped from the main row.
- **Rationale**: Request lists a single play/stop button. Existing `stop` privilege covers it.
- **Alternatives**: Keep pause (rejected: not requested).

## Seekable progress
- **Decision**: Range input for progress; seek via a `seek` action if the backend supports it, otherwise display-only.
- **Rationale**: Spec FR-003. `ma_proxy` actions must be checked at task time; if `seek` is missing, render read-only progress and record as a follow-up.
- **Alternatives**: Add backend seek now (deferred to tasks if trivial).

## Mobile fit
- **Decision**: `viewport-fit=cover`, `100dvh` with `100vh` fallback, `env(safe-area-inset-*)` padding, `min-height: 44px` targets, `text-overflow: ellipsis` on title/artist, `prefers-color-scheme` theming, `min-width: 320px`.
- **Rationale**: Covers FR-007–FR-010, FR-016 with no dependencies.
- **Alternatives**: CSS framework (rejected: overkill).

## Sync and offline
- **Decision**: Keep existing WebSocket + `/player/state` fetch; reconnect with backoff; disable controls when status ≠ connected or socket down; show friendly error toast on failed action.
- **Rationale**: Already present; add only UI states (FR-012–FR-014).

**Result (T003)**: `seek` is supported (`ma_proxy` action `seek` with `position_seconds`, gated by the `forward` privilege). Progress is a seekable range for guests with `forward`, read-only otherwise.
