# UI Contract: Player Screen

## Section order (top to bottom)
| # | Section | Accessible name | Shown when |
|---|---|---|---|
| 1 | Artist and title | `Now playing` | always (empty state if no track) |
| 2 | Track progress | `Track progress` | track has duration |
| 3 | Previous / Play-Stop / Next | `Playback controls` | each button gated by `forward` / `stop` |
| 4 | Volume bar | `Player volume` | `volume` privilege |
| 5 | Search and add | `Add to queue` | `queuing` privilege only |
| 6 | Queue | `Queue` | `queue_visibility` privilege only |

Sections 5 and 6 are absent from the DOM (not just hidden) without the privilege.

## Backend endpoints used (unchanged)
- `GET /api/v1/session` → `{ privileges }`
- `GET /api/v1/player/state` → `MaState` (queue empty without `queue_visibility`)
- `GET /api/v1/player/search?q=` (requires `queuing`)
- `POST /api/v1/player/actions`: `play`, `stop`, `previous`, `next`, `set_volume`, `add_to_queue`
- `WS /api/v1/playback/ws` for live updates

## Layout rules
- No horizontal scroll from 320 px; height `100dvh`; only queue and search results scroll.
- Safe-area padding on all edges; touch targets ≥ 44 px; long text ellipsized.
- Controls disabled and offline banner shown when not connected.
