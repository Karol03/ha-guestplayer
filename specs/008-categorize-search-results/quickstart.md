# Quickstart: Validate Categorized Search

Run the following from the repository root **after implementation**. Prerequisites: repository npm dependencies, Python 3.12+ with the backend test dependencies, and Playwright's browser installed. See the [README](../../README.md) for backend setup. If provisioning a new checkout, use `npm ci` and `npx playwright install`. Leave ports 8000 and 8001 free. Playwright starts local servers and a fake Music Assistant; no live music service or credentials are needed.

```powershell
git --no-pager diff --check
npm run lint
npm test -- apps/player/src/App.test.tsx
ruff check backend/app/api/v1/player.py backend/app/services/ma_proxy.py backend/tests/contract/test_player_queue_search.py backend/tests/fake_music_assistant.py
python -m pytest backend/tests/contract/test_player_queue_search.py backend/tests/unit/test_ma_proxy_authorization.py
npm run build --workspace apps/player
npm run test:e2e -- e2e/player/player.spec.ts
```

`npm run lint` also runs the TypeScript type check. Build the player before the browser test so the guest server serves the updated assets.

## Acceptance Runs

Use deterministic fake catalog responses across the contract and browser tests:

| Scenario | Exercise | Expected outcome |
|---|---|---|
| Default and navigation | In a fresh view, search for a fixture with a track, artist, playlist, and album; give two matches of different types the same title. Switch tabs with pointer and keyboard. | **Songs is selected first**; groups show only their own matches, albums are hidden, and each category is one selection away without another search. |
| Empty and failure states | Search for artist-only results, then an album-only term and a no-match term. Make another dispatched search fail. Repeat in Polish. | Artist-only starts on Songs if the view is fresh and identifies that category as empty; Artists reveals the match. Album-only and no-match responses show search-wide no results. Failure shows the localized error only. |
| Query and language lifecycle | Select Playlists, submit a second query, delay the first response, and repeat with query clearing during a pending request. Change language while results are visible. | No stale response reappears. The current category survives query and language changes; metadata and input remain unchanged. Reloading returns the initial category to Songs. |
| Permissions and queue | Compare search-only, search plus queue-add, and no-search invitations. Add a song and a playlist, and check the queue authorization contract for an artist returned by search. | Authorized song and playlist adds append; denied controls remain hidden; artist matches have no actions and are not offered for queueing. |

Use the [UI contract](contracts/search-categories-ui.md) for exact navigation and feedback expectations and the [API contract](contracts/player-search-api.md) for response compatibility. For the first-use measure, give ten guests unfamiliar with the UI a mixed result set and ask them to locate a specified artist and playlist; at least nine should find both unaided within 30 seconds.
