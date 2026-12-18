# Research: Update Admin Panel GUI

## Integrate the sketch into the live panel

**Decision**: Translate the branded header, grouped cards, compact device tiles, dialogs, new-invitation tile, and footer into the existing React application and stylesheet. Keep the sketch's muted light/dark palette and local icon treatment. Let text and controls wrap where the sketch's fixed spacing would overflow.

**Rationale**: The sketch's JavaScript is explicitly a local demo; the live app already has ingress-aware services, validated invitation creation, and functional QR/link output. The visual reference is `apps/admin/sketch/guestplayer-admin.html`, `guestplayer-admin.css`, and `guestplayer-admin.js`.

**Alternatives considered**: Ship the sketch as a parallel page or embed it unchanged. Either would duplicate the admin entry point and import simulated behavior.

## Project the overview from authoritative records

**Decision**: Join device records by exact invitation ID, retain unmatched devices in a separate group, and use recorded usage rather than the number of tiles. For incoming records, explicit deactivation precedes time-derived labels; use the validity window to distinguish scheduled and expired records that the service may return as `inactive`.

**Rationale**: `packages/shared/src/contracts.ts` provides association, timestamps and usage; `backend/app/services/invitations.py` reports effective status and can purge expired records. The derived labels are display-only and do not grant any access.

**Alternatives considered**: Keep separate tables, group by device name, count tiles as usage, or extend the service contract. None is needed for a reliable UI projection.

## Preserve invitation lifecycle and sharing

**Decision**: Keep the current action eligibility from `InvitationList.tsx`: active invitations can be deactivated, while full, future, or explicitly deactivated invitations can be permanently deleted. Preserve device deactivation and existing invitation form defaults and credentials; show the result only after a successful creation.

**Rationale**: The live app distinguishes `POST .../deactivate` from `DELETE .../{id}`. Deactivation can intentionally preserve access for already joined devices; permanent deletion does not. The prototype's delete and block/unblock actions are not a substitute.

**Alternatives considered**: Copy the mock's single delete action, restore reactivation, or regenerate existing invitation links. These would change access behavior or expose secrets.

## Separate asynchronous state and use native dialog behavior

**Decision**: Load health, guest-player configuration, and the invitations/devices overview independently. Reuse the current service layer and use native modal dialogs with explicit labels, focus handling and relevant pending/error messages. Prefer bundled icons and CSS to extra packages.

**Rationale**: A health or configuration failure should not make existing records disappear; unsuccessful changes must not appear committed. Native dialogs supply modal keyboard behavior while the app explicitly restores logical focus after a mutation. Existing source points are `App.tsx`, `services/adminApi.ts`, `services/healthApi.ts`, `backend/app/admin_app.py`, and `backend/app/core.py`.

**Alternatives considered**: Keep the all-or-nothing initial load, assume saves succeed, or add an external UI kit. These add failure coupling or unnecessary dependencies.
