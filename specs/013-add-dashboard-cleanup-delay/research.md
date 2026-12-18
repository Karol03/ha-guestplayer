# Research: Separate dashboard invitation cleanup delay

## Invitation source

**Decision**: Record a server-assigned source when the manual admin route or `create_fast_invitation` calls the common creation service. Mark pre-migration rows unknown.

**Rationale**: Both routes use the common service, and the original invitation schema has no source. Creation timestamps, validity, usage limits, and privileges can overlap. A single stored source serves cleanup and rendering, including after reload.

**Alternatives considered**: Guess from invitation attributes, or send an extra client-supplied flag. Neither reliably or authoritatively identifies the creation path.

## Upgrade and configuration

**Decision**: Keep `delay_minutes` for direct add-on invitations and add `dashboard_delay_minutes` with the same bounds. Require both while enabled. For upgrades that are enabled, seed the new value once from the existing valid delay. Leave it unset for disabled upgrades.

**Rationale**: Preserves existing opt-in and does not apply the add-on cutoff to dashboard invitations. Retain the single admin config route and merge omitted values under the current write lock so a stale toggle or property save cannot overwrite unrelated preferences.

**Alternatives considered**: A runtime fallback would defeat source isolation. Turning Auto-cleaning off for every upgrade would interrupt an existing enabled installation. A second switch or settings store is unnecessary.

## Cleanup

**Decision**: Extend `clean_empty_invitations` with two source-specific inclusive cutoffs in the existing write transaction. Unknown-source invitations match neither.

**Rationale**: The service already serializes the settings read and eligibility check with settings saves and guest joins. The existing associated-device check protects active and inactive devices without relying on usage counts or status.

**Alternatives considered**: A separate dashboard scheduler or scanning lists in Python would duplicate timing or eligibility behavior.

## Admin presentation

**Decision**: Use a slightly lighter background variant of the existing invitation card and a visible `Dashboard invitation` label; retain status and action styles.

**Rationale**: `InvitationOverview` already renders the same card for each invitation. Reusing the response source also covers locally confirmed rows. Pairing color with text avoids making color the only way to distinguish the source.

**Alternatives considered**: Text opacity, status-badge changes, or a separate invitation group would reduce readability or imply a status and sorting change.
