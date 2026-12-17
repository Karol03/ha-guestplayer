# Research: Invited Device Information

## Invitation delivery

**Decision**: Add `Accept-CH: Sec-CH-UA-Model, Sec-CH-UA-Platform-Version, Sec-CH-UA-Full-Version-List` to successful HTTPS `GET /invitation` HTML responses. Read available hints on the existing same-origin POST; `Sec-CH-UA-Platform` and `Sec-CH-UA` are normally default hints. Do not opt in site-wide, add `Critical-CH`, fetch extra data with JavaScript, or retry a redemption for metadata. Keep `Cache-Control: no-store`; no cache variation is needed for a page whose body doesn't depend on hints.

**Rationale**: The landing page arrives before the POST that creates the registration. Supporting browsers can send the requested headers on that subsequent request; browser policy, support, or proxies may still omit them. The current nginx proxy forwards request headers by default; confirm negotiation through the deployed HTTPS route rather than relying solely on injected test headers. See [Chrome UA Client Hints](https://developer.chrome.com/docs/privacy-security/user-agent-client-hints) and [MDN Client Hints](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Client_hints).

**Alternatives considered**: Request only on the redemption response (too late for that registration); use `Critical-CH` (can repeat a request); add JavaScript high-entropy collection (unnecessary extra code and browser dependence); infer model from legacy strings (unreliable and contrary to the fallback requirement).

## Normalization and fallbacks

**Decision**: Use Structured Fields parsing for quoted strings and brand lists, preferably a small maintained parser rather than ad hoc delimiter splitting. Prefer a specific recognized browser brand from the full-version list; ignore GREASE and never let generic `Chromium` override a recognized product. Fall back to the low-entropy brand list, then conservative legacy browser/system identification for missing fields. Only attach a fallback version when it matches the identified product and is credible; do not treat reduced placeholders as real minor versions. Only the model hint can populate model, and blank or unusable hints leave it unknown. Bound untrusted inputs; invalid data affects only the associated metadata.

**Rationale**: Lists can contain multiple brands in any order, legacy UAs may be reduced, and exact platform versions are not always exposed. Omit a version when its semantics are ambiguous (notably the Windows platform-version hint, which is an API contract version, not a marketing version). Avoid falsely pairing a version from a different browser or system. See [RFC 9651](https://www.rfc-editor.org/rfc/rfc9651), [MDN UA reduction](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/User-agent_reduction), [MDN model hint compatibility](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Sec-CH-UA-Model), and [Microsoft Windows version guidance](https://learn.microsoft.com/en-us/microsoft-edge/web-platform/how-to-detect-win11).

**Alternatives considered**: Assume the first brand is the browser (fails with GREASE or generic brands); save raw headers (unnecessary retention and unhelpful output); require complete metadata (excludes unsupported browsers); map all future Windows values to a single marketing release (misleading).

## Persistence, visibility, and time

**Decision**: Persist only normalized display metadata on the existing device record in the redemption transaction. A nullable summary distinguishes pre-feature records from post-feature registrations with all details unknown. Keep `name` for compatibility and use the persisted registration instant, `created_at`, as the source for Joined. Format the time in the administrator browser's local zone with fixed ASCII digits and order.

**Rationale**: No new timing event, backfill, or public endpoint is needed. The protected list already carries `created_at`; local display matches the existing admin date convention. Bound collection to this display purpose (see [WICG guidance on logging](https://wicg.github.io/ua-client-hints/#logs-debugging-use-case)); the change does not add raw-hint logging or extend retention.

**Alternatives considered**: Build the display from data on each player visit (changes the historical summary and adds collection); overwrite legacy labels (not required and may lose existing information); save a formatted local string (would depend on the joining device's time zone and prevent correct reformatting).
