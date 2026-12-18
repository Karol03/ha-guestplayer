# Research: Auto-cleaning toggle

## Cleanup lifecycle

- **Decision**: Add an independent age-based cleanup pass to the existing admin startup and 60-second cleanup cycle in `backend/app/admin_app.py`. Keep `purge_invitations` unchanged, use separate transactions, and report transient failures without preventing the next tick.
- **Rationale**: The admin process already checks the database schema and runs invitation maintenance without a browser session. Its existing purge removes expired active invitations and applies inactive-invitation rules independent of this preference.
- **Alternatives considered**: A browser timer would stop when the panel closes; a new worker would duplicate scheduling; replacing the existing purge would change expiry behavior.

## Eligibility and concurrency

- **Decision**: Use `invitations.created_at` with the application's UTC ISO timestamp convention, an inclusive cutoff, and a `NOT EXISTS` check on all `devices.invitation_id` associations. Begin a SQLite write transaction before reading the current preference and keep it through the conditional invitation-only deletion.
- **Rationale**: `backend/app/services/invitations.py` records creation time independently of validity; redemption in `backend/app/services/access_tokens.py` also takes a write lock. Either redemption commits a device first and protects the invitation, or cleanup deletes first and redemption follows the existing missing-invitation behavior. A configuration save committed before the cleanup lock is observed, and one that waits for the lock cannot be followed by a deletion based on stale settings.
- **Alternatives considered**: Expiry, validity start, usage counters, and active-device counts measure different things. Selecting candidates outside the write transaction risks stale decisions. The manual deletion helper can remove devices and is not appropriate for this policy.

## Settings and user interaction

- **Decision**: Add a disabled-by-default preference to the existing config singleton and partial GET/PUT contract. Follow the Dashboard invitation footer pattern: separate properties and switch, explicit setup before enabling, and persist the enabled state and whole-minute delay together.
- **Rationale**: `FastInvitationSettings.tsx` provides the interaction model; `backend/app/admin_app.py` already leaves omitted settings unchanged. A 1-to-525,600 minute range matches the product's existing minute-based invitation settings scale and keeps cutoff arithmetic bounded.
- **Alternatives considered**: Do not add a separate endpoint, enable on property save, ship a default age, or start polling the overview. The setting controls when an invitation becomes eligible; the service's existing minute cadence controls when it is checked.
