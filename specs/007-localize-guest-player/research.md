# Research: Polish and English Guest Player

## Browser language and preference

**Decision**: Before rendering any player text, read a saved `pl` or `en` override. Otherwise scan `navigator.languages` in order, matching Polish and English by case-insensitive primary language subtag. If the list is unavailable or empty, use `navigator.language`; if no supported preference matches, use `en`. Update the document language on initialization and when the guest switches. Keep an explicit choice in origin-local browser storage and continue in memory if a read or write is blocked.

**Rationale**: This preserves the browser's ranking and allows regional variants without duplicating translations. The player shell has an empty root, so it can resolve the language before showing text without involving the server or the invitation flow. See [browser language preferences](https://html.spec.whatwg.org/multipage/system-state.html#dom-navigator-languages-dev), [web storage](https://html.spec.whatwg.org/multipage/webstorage.html#the-localstorage-attribute), and [HTML language declarations](https://www.w3.org/International/questions/qa-html-language-declarations).

**Alternatives considered**: Using only `navigator.language` would ignore a supported language lower in the rankings. Using `Accept-Language`, cookies, or server storage would duplicate browser selection logic or add data to guest requests without a requirement for server-rendered localization.

## Translation ownership and errors

**Decision**: Keep two local, type-checked catalogs with matching keys. Resolve player-owned text during rendering, including dynamic accessible names and placeholders. Store semantic error keys or existing result statuses rather than rendered strings, so an error already on screen relocalizes when the language changes. Map unknown errors to generic local copy.

**Rationale**: `PlayerPage.tsx` currently displays an action result's `message` and stores rendered error text. Translating at the UI boundary avoids changing the meaning or schema of HTTP and WebSocket responses. Keep localization out of effects that fetch state, send searches or actions, and open sockets; language changes should not repeat those operations. Keep metadata opaque.

**Alternatives considered**: Server-translated errors create a language negotiation dependency across transports. An external localization library adds a dependency for two static catalogs without a current need for remote translations.

## UTF-8 through HTTP and both WebSocket directions

**Decision**: Keep catalogs and player assets in UTF-8 and retain the existing UTF-8 HTML declaration. Keep the existing single `encodeURIComponent` call for search, standard UTF-8 JSON for HTTP bodies, and JSON **text** frames for both the guest and Music Assistant WebSockets. Assert exact decoded Unicode values across the real handlers, and change serializers only if a regression test reveals data loss.

**Rationale**: `playerApi.ts` already encodes queries and stringifies JSON. The guest socket accepts text, measures the UTF-8 byte budget, and sends JSON; `music_assistant.py` exchanges JSON text using `websockets`. These boundaries do not need a new encoding scheme. JSON escapes and literal UTF-8 characters are equivalent after parsing. See [JSON encoding and escapes](https://www.rfc-editor.org/rfc/rfc8259.html#section-8.1), [URL encoding](https://url.spec.whatwg.org/#percent-encode-after-encoding), and [WebSocket text frames](https://www.rfc-editor.org/rfc/rfc6455.html#section-5.6).

**Alternatives considered**: Binary frames, manual transcoding, and double URL escaping would add incompatibilities. Forcing JSON to emit literal diacritics instead of `\u` escapes would change wire appearance without improving fidelity.
