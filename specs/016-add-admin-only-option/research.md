# Research: Admin Only Panel Access

## Home Assistant ingress registration

**Decision**: Set the static add-on manifest `panel_admin` to `false` and enforce the runtime `admin_only` option inside GuestPlayer after Supervisor has verified the user. Keep sidebar enablement independent.

**Rationale**: Supervisor's static flag controls both sidebar membership and ingress route authorization. Core creates ingress sessions for logged-in non-admin users; Supervisor's tests admit them when `panel_admin` is false and deny them when true. A regular user may therefore see the enabled sidebar entry while GuestPlayer is in restricted mode, but cannot load the panel. Dashboard clients still need a valid user-bound ingress session; do not promise arbitrary iframe compatibility.

**Alternatives considered**: Leaving the flag enabled prevents the off mode from working. Toggling it using Supervisor's options interface is unsupported: the mutable `ingress_panel` setting controls sidebar enablement, not administrator restriction. A second listener or alternate ingress path adds unnecessary exposure and complexity.

**Sources**: [Supervisor proxy authorization](https://github.com/home-assistant/supervisor/blob/2026.10.4/supervisor/api/ingress.py#L175-L197), [Supervisor role tests](https://github.com/home-assistant/supervisor/blob/2026.10.4/tests/api/test_ingress.py#L229-L277), [options schema](https://github.com/home-assistant/supervisor/blob/2026.10.4/supervisor/api/apps.py#L125-L135), [Core ingress session creation](https://github.com/home-assistant/core/blob/2026.10.4/homeassistant/components/hassio/websocket_api.py#L122-L139), [frontend app panel](https://github.com/home-assistant/frontend/blob/08ff9dd2c6d1af001cc2495d5b892a704701f967/src/panels/app/ha-panel-app.ts#L261-L274).

## Runtime configuration and trust

**Decision**: Define a Home Assistant boolean `admin_only` defaulting to `true`. Read it at startup using the existing options loader in `start.sh`, and pass a dedicated value to the admin process only. Missing or non-boolean option values leave access restricted; log an invalid value without logging its contents. Keep the existing Supervisor version check, ingress-only nginx listener, identity and optional token checks, and API request-origin protections.

**Rationale**: Only explicit boolean `false` should widen access. `backend/app/auth/admin.py` already centralizes ingress verification for assets and APIs. Supervisor sets the verified identity and optional role groups; a missing group never grants administrative authority. The public guest app is served separately and need not consume the option.

**Alternatives considered**: Storing policy in SQLite or making it mutable from the panel would add a second configuration authority and could let a delegate widen permissions. Treating a missing role header as a trusted login without verifying the identity and source would not meet the panel's authentication requirements.

**Sources**: [Supervisor identity headers](https://github.com/home-assistant/supervisor/blob/2026.10.4/supervisor/api/ingress.py#L400-L419), [Supervisor role mapping](https://github.com/home-assistant/supervisor/blob/2026.10.4/supervisor/const.py#L620-L653), [Home Assistant ingress guide](https://github.com/home-assistant/contributors.home-assistant.io/blob/1130022dbd996f7966b104f9244fe69429d40b8b/src/content/docs/apps/guides/ingress.md#L45-L56).

## Delegated panel use vs. maintenance

**Decision**: Use two authorization policies over the same verified identity: normal panel operations follow the switch; administrator policy changes, diagnostics event listing, and backups always follow the existing role and allow-list policy. Omit the allow-list field from configuration reads by delegates; normal config reads must still work while the saved allow-list is invalid in open mode.

**Rationale**: `backend/app/admin_app.py` combines normal panel settings and the allow-list in one config endpoint. A signed-in delegate must not be able to change who regains access when the option returns to on. The frontend does not consume the allow-list, diagnostics events, or backup operations. Keep the response for administrators who meet the existing policy; the shared type can model omission for delegated users.

**Alternatives considered**: Applying the allow-list in open mode contradicts "any logged HA user". Delegating maintenance would expand access beyond using the panel. Blocking config reads for all users when the inactive list is invalid would break the normal panel in open mode; replacing bad data with a synthetic empty allow-list could misrepresent recovery state.
