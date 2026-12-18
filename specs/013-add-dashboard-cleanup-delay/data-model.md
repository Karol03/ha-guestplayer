# Data Model: Invitation source and cleanup delays

| Entity | Fields | Rules |
|---|---|---|
| Invitation | `id`, `created_at`, `source` | Source is immutable and server-assigned: `addon`, `dashboard`, or `unknown`. Add a non-null constrained source column with an `unknown` default for pre-existing rows. Both production creation paths explicitly set a known source and return it in admin representations. |
| Auto-cleaning preference | `enabled`, `delay_minutes`, `dashboard_delay_minutes` | Each set delay is a strict integer from 1 to 525,600 minutes. `delay_minutes` retains its existing persisted key for the add-on delay. Both must be non-null when enabled. |
| Device | `invitation_id` | Any associated row protects the invitation from age-based removal, regardless of device activity. |

## Migration and state transitions

- Register the next SQLite migration in `backend/app/core.py` so it runs before startup cleanup. Backfill no source guesses; pre-existing invitations remain `unknown`.
- Initialize the new setting only if missing: copy the existing valid add-on delay if enabled, otherwise leave it null. The fresh configuration is off with both values unset. Re-running startup or migration checks must not overwrite independently saved values.
- Properties save the two delays together without changing `enabled`. A separate toggle changes only `enabled`; turning off retains both values.
- At each existing check, enabled cleanup matches `addon` at `creation + add-on delay` and `dashboard` at `creation + dashboard delay`, using the corresponding inclusive UTC cutoff. `unknown` never qualifies. A delay edit does not alter an invitation's creation time.
- Keep preference reads and deletion in the existing transaction serialized with settings writes and guest joins. Age-based removal only deletes qualifying invitation rows and their existing dependent records; it never deletes a device. No change to ordinary expiry or manual lifecycle.
