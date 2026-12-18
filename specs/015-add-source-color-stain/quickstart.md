# Quickstart: Validate Search Artwork Stains

Run after implementation from the repository root with Python 3.12+, Node.js/npm, Ruff, and Playwright Chromium. Set up dependencies as described in the [README](../../README.md); if needed, run `npm ci` and `npx playwright install chromium`. Use the existing isolated Playwright test servers (ports 8000 and 8001 must be free). No live Music Assistant credentials are required.

```powershell
git --no-pager diff --check
ruff check backend\app\services\ma_proxy.py backend\tests\contract\test_player_queue_search.py backend\tests\fake_music_assistant.py
python -m pytest backend\tests\contract\test_player_queue_search.py
npm run lint
npx tsc --noEmit --target ES2022 --module ESNext --moduleResolution Bundler --jsx react-jsx --strict --skipLibCheck apps\player\src\main.tsx
npm test -- apps/player/src/App.test.tsx
npm run build --workspace apps/player
npm run test:e2e -- e2e/player/player.spec.ts --workers=1
```

Build before running Playwright. Use the existing fake search and artwork fixtures to exercise these scenarios:

| Scenario | Expected outcome |
|---|---|
| Provider resolution | Across songs, artists, and playlists, exercise the five recognized providers, duplicate titles with different providers, an exact instance mapping, and a saved streaming item. A local-file item alone uses Local Library. Check all six computed fills against the [contract](contracts/search-artwork-stain.md). |
| Unknown and artwork failure | Unrecognized, missing, malformed, or ambiguous metadata gives loaded art the Unknown fill. Pending, missing, and failed images show the original unstained vinyl placeholder. |
| Layout and lifecycle | At phone and desktop widths, including a scrollable list, verify the paint is visible outside the image and does not overlap adjacent content. Compare row bounds before and after the image loads. Switch categories and replace or clear the query during delayed image loading; verify no stale stain appears. |
| Scope and accessibility | Verify unchanged queue actions and search visibility with and without permission, no extra keyboard focus or screen-reader name, and no stain in Queue or Now Playing. |

For the first-use measure, show a labeled provider swatch and a result list with mixed providers. At least nine of ten guests unfamiliar with the UI should identify a result from that provider within ten seconds of results appearing, without opening a result.
