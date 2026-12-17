# Contract: Guest Player Language and UTF-8

## Player interface

- On the first rendered player screen, a valid saved `pl` or `en` choice wins. Otherwise choose the first supported language from the browser list, matching regional variants, or English if none matches. Use the single browser language when the ranked list is absent or empty.
- A keyboard-operable selector offers **Polski** and **English** anywhere the player shell is open. An explicit choice updates visible and accessible text and the document language in place, persists when storage is available, and does not reload, reconnect, submit another query, or change session state.
- Player labels, placeholders, and feedback use the selected language. Display status-specific local messages when possible and a generic local message otherwise. Do not display raw service errors. Leave media metadata and user-entered text as provided.

## Existing transport interfaces

| Boundary | Encoding and fidelity |
| --- | --- |
| Built player assets and served HTML | UTF-8 source/catalog text and UTF-8 HTML declaration. |
| Browser to GuestPlayer HTTP | Use one UTF-8 URL encoding pass for `/api/v1/player/search?q=...`; serialize action requests as UTF-8 JSON. After parsing, the query or string action parameter equals the supplied value. |
| GuestPlayer to browser HTTP | Keep UTF-8 JSON on the existing session, player state, queue, search, and action routes. Preserve decoded metadata and identifiers. |
| Guest playback WebSocket, both directions | `/api/v1/playback/ws` continues to use UTF-8 JSON text messages (`subscribe` or `action` in; `state` or `result` out). Preserve opaque request IDs and metadata; keep the existing byte-based message limit. |
| GuestPlayer to and from Music Assistant | Keep UTF-8 JSON text commands, replies, and events. Search strings and opaque arguments arrive intact; returned metadata passes through without recoding or translation. |

JSON escapes are allowed if the decoded result is identical. No new locale header, query argument, cookie, message field, route, or authentication rule is introduced.
