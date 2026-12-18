# Feature Specification: Auto-cleaning toggle for invitations

**Feature Branch**: `master` (existing branch; no feature branch created)

**Created**: 2026-12-18

**Status**: Draft

**Input**: User description: "Implement 'Auto-cleaning toggle' that will periodically remove empty invitations."

**Planning clarification**: Place the control in the admin footer alongside Dashboard invitation. The administrator sets a delay in minutes in its properties. When enabled, invitations old enough to meet that delay are deleted if no devices are associated.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Configure and run Auto-cleaning (Priority: P1)

As an administrator, I want to set a delay and turn on **Auto-cleaning** from the admin footer so empty invitations disappear without manual deletion.

**Why this priority**: Repeated invitation creation can clutter the overview with links that never admitted a guest.

**Independent Test**: Create unexpired invitations above and below the configured age and another old enough with an associated device. Enable Auto-cleaning, close the panel, and verify on reopening after the next cycle that only the old enough empty invitation was removed.

**Acceptance Scenarios**:

1. **Given** no delay is saved, **When** the administrator tries the footer switch, **Then** the properties open and the switch stays off. Saving a valid delay still leaves it off until the administrator turns it on separately.
2. **Given** Auto-cleaning is on, **When** a cleanup runs, **Then** it deletes invitations that reached the configured age and have no associated devices, even if they are still valid. It retains younger invitations and those with associated devices under the new rule.
3. **Given** an eligible invitation from either manual or dashboard creation, **When** cleanup runs, **Then** the same eligibility rules apply.
4. **Given** a guest without administrator privileges, **When** they attempt to change Auto-cleaning or its delay, **Then** the saved settings stay unchanged.
5. **Given** a blank, out-of-range, or fractional delay, **When** the administrator tries to save it, **Then** they see a validation message and saved settings are unchanged.

### User Story 2 - Keep cleanup under administrator control (Priority: P2)

As an administrator, I want to see whether Auto-cleaning is on and turn it off without losing my delay setting.

**Why this priority**: Automatic removal is permanent and should never begin without the administrator's choice.

**Independent Test**: Upgrade with an unexpired empty invitation, save a delay and enable cleanup, verify both survive a restart, then disable it and verify that an old enough unexpired empty invitation is retained.

**Acceptance Scenarios**:

1. **Given** a new installation or an upgrade without a saved preference, **When** the administrator opens the panel, **Then** Auto-cleaning is off and no delay is set.
2. **Given** the administrator has saved a delay and either switch state, **When** they reload the panel or restart GuestPlayer, **Then** the panel shows both saved values.
3. **Given** Auto-cleaning was on, **When** the administrator turns it off, **Then** age-based deletion stops, the saved delay is retained, and previously removed invitations do not return. Existing expiry cleanup is unaffected.
4. **Given** a preference change cannot be saved, **When** the administrator uses the toggle, **Then** the panel reports the failure and continues to show the last saved state.

### Edge Cases

- An invitation is old enough at exactly its creation time plus the configured delay. Any associated device prevents age-based removal, including an inactive one. Eligibility is checked at removal, so a device that joins before removal protects the invitation.
- Saving a new delay while enabled applies it to all existing and future invitations at the next run, without resetting their creation times.
- If no invitation qualifies, the run removes nothing. If cleanup cannot complete, the failure is recorded for administrators to diagnose and eligible invitations are reconsidered at the next scheduled run.
- No cleanup takes place while GuestPlayer is stopped. When it starts again with Auto-cleaning on, the startup check includes overdue invitations.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The admin footer MUST show a labeled **Auto-cleaning** switch and a separate properties control, following the **Dashboard invitation** pattern. Properties MUST explain that empty invitations may be removed before expiry. Only administrators may change these settings.
- **FR-002**: Auto-cleaning MUST default to off with no saved delay on new installs and upgrades. Saving a whole-minute delay from 1 to 525,600 MUST preserve the switch state. Enabling without a saved delay MUST open properties and leave the switch off. The saved state and delay MUST persist across panel reloads and GuestPlayer restarts. A failed save MUST be reported without showing the requested state as saved.
- **FR-003**: GuestPlayer MUST check eligibility at startup and once per minute during normal operation while Auto-cleaning is enabled, regardless of whether the admin panel is open.
- **FR-004**: A cleanup run MUST permanently remove invitations whose age since generation is at least the saved delay and which have no associated devices. The rule MUST apply to manual and dashboard invitations, regardless of invitation validity or past use, using the current saved delay and device associations at removal.
- **FR-005**: Age-based cleanup MUST NOT remove associated devices or revoke existing device access. Existing invitation expiry, deactivation, and manual deletion rules MUST remain unchanged.
- **FR-006**: Once disabling is saved, no further age-based removals may take effect. Disabling MUST preserve the saved delay and MUST NOT restore invitations already removed.
- **FR-007**: A cleanup run with no eligible invitations MUST leave the overview unchanged. A failed run MUST make the failure available for administrator diagnosis and MUST NOT prevent subsequent scheduled runs.

### Key Entities *(include if feature involves data)*

- **Invitation**: A manually or dashboard-generated guest invitation with a creation time and zero or more associated devices.
- **Auto-cleaning preference**: A GuestPlayer-wide on/off choice and optional saved delay in whole minutes, managed by administrators.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In a healthy instance with Auto-cleaning enabled, 100% of eligible invitations are absent on refresh after the first scheduled check following eligibility, or after the startup check if already eligible on restart.
- **SC-002**: Across two scheduled cleanup runs using unexpired invitations, zero younger invitations or invitations linked to devices are removed, and zero existing devices lose access because of age-based cleanup.
- **SC-003**: At least 90% of administrators in a usability check can locate the toggle, correctly explain what it removes, and change its state on their first attempt within one minute.
- **SC-004**: Across two cleanup intervals after disabling, including after a restart, zero otherwise eligible unexpired invitations are removed by age-based cleanup.

## Assumptions

- "Empty" means no device is currently associated, not zero historical uses or zero active devices. An empty shared link or QR code can stop accepting joins before its original expiry.
- A configurable cleanup frequency, a run-now action, live overview refresh, and recovery of removed invitations are out of scope. The next overview load reflects removals.
- The timer measures from invitation generation, not from its validity start, last use, or the time it became empty. Existing expiry and manual lifecycle rules run independently of this feature.
