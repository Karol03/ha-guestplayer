# Quickstart: Validate Guestplayer Search Artwork

After implementation, run from the repository root with Python 3.12+, Node.js/npm, Ruff, and Playwright Chromium. Use an isolated test instance; leave ports 8000 and 8001 free. If dependencies are missing, install them as described in the [README](../../README.md), run `npm ci`, and run `npx playwright install chromium`.

```powershell
git --no-pager diff --check
ruff check backend\app\api\v1\player.py backend\app\services\ma_proxy.py backend\app\services\search_artwork.py backend\tests\contract\test_player_queue_search.py backend\tests\fake_music_assistant.py
python -m pytest backend\tests\contract\test_player_queue_search.py backend\tests\unit\test_ma_proxy_authorization.py
npm run lint
npm test -- apps/player/src/App.test.tsx
npm run build --workspace apps/player
npm run test:e2e -- e2e/player/player.spec.ts
```

Build before Playwright so the guest server serves the updated player assets. Use deterministic fake Music Assistant search and image responses; automated tests require no live credentials.

| Scenario | Exercise and expected outcome |
|---|---|
| Left-aligned results only | Search for artwork-bearing songs, artists, and playlists, including distinct images for duplicate titles. Switch tabs at phone and desktop widths. The correct small thumbnail sits left of the text in each visible row. Queue a result and view a playing track; neither the queue nor Now Playing has an artwork slot. |
| Vinyl fallback | Include missing and unsupported references, delayed responses, an unavailable image, and a decode failure. The theme-matched vinyl glyph occupies the same slot while pending and after failure; text and permitted actions are usable before load. No broken-image icon, row shift, or search error appears. |
| Lifecycle and access | Replace and clear a query while old imagery is pending. Old artwork never appears beside new results. Search-only sessions can retrieve artwork but not queue songs; sessions without search, revoked sessions, and a second device using the first device's result ID cannot retrieve it. |
| Upstream boundary | Validate fixed-path retrieval for a permitted raster response and rejection for redirect, unexpected content, and oversized payloads. Check that responses and browser requests expose no upstream source metadata or credentials. |
| Existing navigation | Exercise keyboard and touch, empty categories, zero matches, and search errors. Images add no focus stops or duplicate announcements, and existing localized feedback and queue behavior remain intact. |

Use the [contract](contracts/search-artwork.md) for precise response and UI expectations. For the first-use measure, provide a reference image and a category with two visually distinct matches that share a title: at least nine of ten guests unfamiliar with the UI should identify the correct match without help within 15 seconds of results appearing.
