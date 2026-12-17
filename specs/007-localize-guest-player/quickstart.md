# Quickstart: Validate Guest Player Localization

Run from the repository root after implementation. Use the project's Node/npm dependencies, Playwright Chromium, and Python 3.12+ with the backend test dependencies. See [README](../../README.md) for dependency setup. Playwright starts local guest and admin servers and a fake Music Assistant on an ephemeral loopback port; leave ports 8000 and 8001 free. No live Music Assistant or credentials are required.

```powershell
npm run lint
npm test -- apps/player
npm run build --workspace apps/player
npm run test:e2e -- e2e/player/player.spec.ts
python -m pytest backend/tests/contract/test_player_queue_search.py backend/tests/contract/test_player_actions.py backend/tests/contract/test_playback_websocket.py backend/tests/integration/test_ma_state_fanout.py
```

To rerun only the browser-to-Music-Assistant round trip after building the player:

```powershell
npm run test:e2e -- e2e/player/player.spec.ts --grep "preserves Polish text"
```

The fake returns the Polish result only when the decoded query matches exactly. Adding that result triggers a queue event from the fake; Playwright checks both the real guest WebSocket frame and the rendered title and artist. The backend tests separately verify inbound WebSocket action text.

| Scenario | Exercise | Expected result |
| --- | --- | --- |
| Locale detection | Start with preferences `fr-FR, pl-PL, en-GB`; repeat with English first, unsupported only, and no preference. Seed a conflicting legacy `guestplayer.locale` value and open and reload the player. | First player text and document language agree; browser ranking and English fallback follow the [contract](./contracts/player-localization.md). The legacy value has no effect and is left untouched. |
| Screen coverage | Open the player with browser preferences for each language. Trigger no results, offline, unavailable action, missing invitation, and access-ended states. Exercise a small viewport. | Visible text and accessible labels use the detected language. There is no language selector, unauthorized controls stay hidden, and longer Polish copy remains usable. |
| HTTP and upstream search | Search for `Zażółć gęślą jaźń + & %` through the browser and assert the fake Music Assistant receives that exact query argument. Return Polish title and artist values through the fake, and check the decoded HTTP response and rendered browser text. Also send a valid action using a seeded non-ASCII opaque queue item ID and check the upstream argument. | HTTP query and body values survive decoding; response data and rendered strings match exactly, with no double escaping or replacement characters. |
| Bidirectional WebSocket | Connect to the authenticated guest socket, subscribe, and send an allowed action in a JSON text frame with a Polish opaque request ID; assert the matching result ID. Push Polish track/queue metadata from the fake Music Assistant and check the resulting guest `state` frame and browser rendering. | Both frame directions preserve decoded strings exactly. Existing authorization and byte limits still apply. |
