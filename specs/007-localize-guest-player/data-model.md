# Data Model: Polish and English Guest Player

| Entity | Fields | Rules |
| --- | --- | --- |
| Browser language preferences | `BrowserLanguagePreferences.rankedTags`: ordered browser language tags; `BrowserLanguagePreferences.singleTag`: single language when the list is unavailable or empty | Read at initialization; compare primary subtags case-insensitively. Unknown and empty tags grant no match. |
| Explicit player preference | `ExplicitPlayerPreference.locale`: optional saved `pl` or `en`, scoped to the guest player's origin and browser profile | Accept only supported values. Save on explicit choice, not auto-selection. Read/write failure does not block current-page use. |
| Active locale | `ActiveLocale.locale`: `pl` or `en` | One value controls the rendered catalog and document language. Saved choice wins, then first supported browser preference, then English. Switching changes this value without replacing the player session. |
| Player-owned message | `PlayerMessage.key`: stable message key; `PlayerMessage.values`: optional values such as a track title in a control label | Both catalogs must cover the same keys. Resolve a message in the active locale at render time. Dynamic text remains unchanged when interpolated. Unknown action failures use a generic key. |
| Search and media text | `SearchAndMediaText.query`, `SearchAndMediaText.title`, `SearchAndMediaText.artist`, `SearchAndMediaText.album`, and `SearchAndMediaText.identifier`: existing Unicode values | Preserve decoded values across the existing transport and UI. Never translate or transliterate supplied values; only display a localized placeholder when needed. No new fields, normalization, or persistence. |

These are field references for the design and tasks, not new runtime objects or wire fields.
