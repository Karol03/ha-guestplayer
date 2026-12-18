# Research: Fast Invitation QR Codes for Home Assistant

## Dashboard transport

The built-in Ingress invitation page now provides the no-install dashboard path. The earlier Lovelace resource decision below applies only to the legacy standalone card.

**Decision**: Ship a small custom Lovelace card as a GuestPlayer release asset, installed as a same-origin Home Assistant dashboard resource. Use the logged-in `hass.callWS` connection to resolve the app's ingress URL and create a fresh session for the requesting user before each explicit trigger. Reuse the HA cookie conventions and post through the existing GuestPlayer admin boundary. Fail closed if session establishment or URL validation fails.

**Rationale**: The [custom card interface](https://contributors.home-assistant.io/frontend/custom-ui/card/) supplies the authenticated `hass` object. HA [Core's ingress handlers](https://github.com/home-assistant/core/blob/588dd5ccb22fffa42fe69f4353de082050379049/homeassistant/components/hassio/websocket_api.py#L158-L226) enforce panel access and bind the ingress session to the connection's user; the [HA frontend ingress helper](https://github.com/home-assistant/frontend/blob/4977abb1871c9261f9f990ea463a02b1798462d5/src/data/hassio/ingress.ts#L6-L34) shows the matching cookie contract. This preserves current GuestPlayer server verification and keeps invitation results local to the requesting card. These ingress WebSocket methods are HA implementation interfaces, not a guaranteed custom-card API: isolate the adapter and require real-instance compatibility verification before release. Missing interfaces produce an unavailable state, not a fallback to public access.

**Alternatives considered**: A built-in dashboard button [calls a service without consuming its response](https://github.com/home-assistant/frontend/blob/4977abb1871c9261f9f990ea463a02b1798462d5/src/panels/lovelace/common/handle-action.ts#L180-L199), so it cannot directly show a fresh result. A custom integration with response-capable actions would still need a presenter and a secure integration-to-add-on bridge; defer that until a service-call or automation use case is requested. Shared entities and unauthenticated webhook triggers are unsuitable for returning a private invitation.

## Preset persistence

**Decision**: Add one disabled-by-default preset to the existing SQLite configuration singleton and extend the admin configuration contract additively. Validate the entire object before saving. Serialize generation and preset writes so generation never combines fields from different saves.

**Rationale**: `backend/app/admin_app.py` already reads and writes DB-backed admin settings, and `backend/app/core.py` already runs ordered migrations. Existing callers omit the new field and retain their current behavior. A committed disable affects future triggers but not previously issued invitations.

**Alternatives considered**: Add-on YAML settings would make changes operational rather than immediate and would split admin settings across surfaces. A separate preset table is unnecessary for one installation-wide preset.

## Invitation creation

**Decision**: Add a preset-only POST under the admin invitation router. Reuse HTTPS address validation and the shared invitation creation path. Compute start and end from one server UTC timestamp; constrain duration, use count, and privileges to values that the existing invitation model supports.

**Rationale**: `backend/app/api/v1/admin_invitations.py` and `backend/app/services/invitations.py` already establish the canonical validation, hashing, and persistence behavior. The result can use the current creation response without changing guest redemption or exposing tokens in invitation lists.

**Alternatives considered**: Posting the saved values from the browser to the manual route would allow per-request overrides and could use stale settings. Implementing a separate invitation type would duplicate access rules.

## QR rendering and sharing

**Decision**: Reuse the existing guest URL builder and local QR library. Render the new code on the dashboard and offer a standalone image from the existing admin creation result. Keep the link copyable after a render failure and clear stale results before requesting a fresh one.

**Rationale**: `apps/admin/src/services/invitationUrl.ts` places the token in the URL fragment; `InvitationGenerator.tsx` already renders locally. Shared behavior makes the link and image consistent and avoids disclosing invitation links to a third party.

**Alternatives considered**: Permanent server-hosted image URLs would require storing or reconstructing token-bearing data and introduce caching and access risks. External QR generation would disclose the invitation URL.
