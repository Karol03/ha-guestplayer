# Contract: Guest Player Language and UTF-8

## Player interface

- At page load, use the first supported language from `navigator.languages`, matching regional variants of Polish and English. Use `navigator.language` when the ranked list is absent or empty. Fall back to English if the applicable preferences contain no supported language.
- Set `<html lang>` before the first player render. The detected language stays fixed for the life of the page. No player state exposes a language selector; the player neither reads nor writes a saved choice, and legacy values are ignored.
- Player labels, placeholders, and feedback use the detected language. Display status-specific local messages when possible and a generic local message otherwise. Do not display raw service errors. Leave media metadata and user-entered text as provided.

## Existing transport interfaces

| Boundary | Encoding and fidelity |
| --- | --- |
| Built player assets and served HTML | UTF-8 source/catalog text and UTF-8 HTML declaration. |
| Browser to GuestPlayer HTTP | Use one UTF-8 URL encoding pass for `/api/v1/player/search?q=...`; serialize action requests as UTF-8 JSON. After parsing, the query or string action parameter equals the supplied value. |
| GuestPlayer to browser HTTP | Keep UTF-8 JSON on the existing session, player state, queue, search, and action routes. Preserve decoded metadata and identifiers. |
| Guest playback WebSocket, both directions | `/api/v1/playback/ws` continues to use UTF-8 JSON text messages (`subscribe` or `action` in; `state` or `result` out). Preserve opaque request IDs and metadata; keep the existing byte-based message limit. |
| GuestPlayer to and from Music Assistant | Keep UTF-8 JSON text commands, replies, and events. Search strings and opaque arguments arrive intact; returned metadata passes through without recoding or translation. |

JSON escapes are allowed if the decoded result is identical. No new locale header, query argument, cookie, message field, route, or authentication rule is introduced.
