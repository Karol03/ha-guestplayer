# Feature Specification: Separate auto-cleaning delay for dashboard invitations

**Feature Branch**: `master` (existing branch; no feature branch created)

**Created**: 2026-12-18

**Status**: Draft

**Input**: "Implement second auto-cleaning time for dashboard invitations." Planning clarification: the current delay applies only to invitations created directly in the add-on; dashboard-generated invitations get an equivalent independent delay and a slightly lighter appearance in the admin panel.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Clean up each invitation source on its own schedule (Priority: P1)

As an administrator, I want separate cleanup delays for empty add-on and dashboard invitations so I can manage quickly shared links without changing how long directly created links are kept.

**Why this priority**: Independent delays are the primary behavior change.

**Independent Test**: Save delays of 30 minutes for add-on invitations and 5 minutes for dashboard invitations. Turn on Auto-cleaning and create one empty invitation each way with comparable creation times and validity exceeding 30 minutes. At the first check at or after 5 minutes, but before 30 minutes, only the dashboard invitation should be removed.

**Acceptance Scenarios**:

1. **Given** a shorter dashboard delay, **When** otherwise eligible empty invitations have reached that delay but not the add-on delay, **Then** only the dashboard invitation is removed.
2. **Given** a longer dashboard delay, **When** otherwise eligible empty invitations reach the add-on delay but not the dashboard delay, **Then** only the add-on invitation is removed. The dashboard invitation becomes eligible at its own threshold.
3. **Given** an invitation with an associated device or an invitation predating source tracking, **When** either delay elapses, **Then** age-based cleanup does not remove that invitation, regardless of device activity.

---

### User Story 2 - Configure both delays under one switch (Priority: P2)

As an administrator, I want both delays in Auto-cleaning properties and one switch so I can understand what's configured and control when automatic removal is active.

**Why this priority**: Permanent deletion must stay under administrator control without interrupting existing enabled installations.

**Independent Test**: Try to enable Auto-cleaning with a missing delay, save two valid delays, enable it, then disable it and restart. Verify both values persist and age-based removal is off.

**Acceptance Scenarios**:

1. **Given** either delay is missing, **When** the administrator attempts to enable Auto-cleaning, **Then** properties open with setup guidance and the switch stays off.
2. **Given** an invalid delay or a failed save, **When** the administrator submits the properties, **Then** the panel explains the problem and neither saved delay nor the switch changes.
3. **Given** Auto-cleaning was enabled before upgrading, **When** the upgrade completes, **Then** it remains on and both delays initially match the previously saved delay. Later edits to either value do not change the other.
4. **Given** Auto-cleaning was off before upgrading, **When** the upgrade completes, **Then** it stays off, the existing delay is retained if present, and no dashboard delay is set. Both values are unset on a new installation.
5. **Given** both delays are saved, **When** the administrator reloads the panel or restarts GuestPlayer, **Then** the values persist. Turning cleanup off stops age-based deletion without clearing either delay.
6. **Given** someone without administrator privileges, **When** they attempt to change the settings, **Then** the saved values and switch stay unchanged.

---

### User Story 3 - Recognize dashboard invitations in the admin panel (Priority: P3)

As an administrator, I want dashboard invitations to appear slightly lighter so I can distinguish their source at a glance.

**Why this priority**: A visible distinction makes the two cleanup categories understandable in the overview.

**Independent Test**: With cleanup off, create one invitation from each source. Open the admin overview and verify that the dashboard invitation alone has the lighter card background and a readable source label.

**Acceptance Scenarios**:

1. **Given** dashboard, add-on, and older unclassified invitations, **When** the overview is displayed or reloaded, **Then** only the dashboard invitation gets the lighter background and a visible text label identifying its source.
2. **Given** the dashboard card's different background, **When** an administrator reads its status or uses an existing action, **Then** text and controls remain readable and work as before.

### Edge Cases

- The age threshold is inclusive and measured from creation, not the validity start or last use. Equal delays yield equal thresholds without making one a fallback for the other.
- A device associated before removal protects the invitation. Editing a delay applies at the next check to existing and future invitations of that source, without resetting their age.
- Older invitations with unknown source retain their ordinary lifecycle but are not assigned a delay or a dashboard appearance.
- Normal expiry, deactivation, and manual deletion remain independent. A longer age delay does not extend invitation validity.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Auto-cleaning properties MUST show clearly labeled add-on and dashboard delays in minutes, each accepting whole numbers from 1 to 525,600. Only administrators may change them. Invalid input or a failed save MUST be reported without changing saved preferences.
- **FR-002**: The existing Auto-cleaning switch MUST control both delays. Both delays MUST be saved before enabling; an enable attempt with either missing MUST show setup guidance and leave the switch off. Saving the delays MUST NOT enable cleanup, and disabling MUST NOT clear them. Saved values and the switch MUST persist across reloads and restarts.
- **FR-003**: On upgrade, the add-on delay and switch state MUST be retained. Only installations with Auto-cleaning already enabled MUST initialize the dashboard delay from the saved add-on delay, and only once. Disabled upgrades MUST leave the dashboard delay unset; new installations MUST start off with neither delay set.
- **FR-004**: With Auto-cleaning on, existing startup and once-per-minute checks MUST permanently remove invitations that have reached the delay for their recorded source and have no associated device at removal. The add-on delay MUST apply only to direct add-on creations, and the dashboard delay only to dashboard creations. Unknown-source invitations MUST not be removed by age-based cleanup.
- **FR-005**: Age-based cleanup MUST NOT remove an associated device or affect device access. Existing expiry, deactivation, manual deletion, and invitation validity behavior MUST remain unchanged.
- **FR-006**: The admin overview MUST use a slightly lighter card background and a readable source label for dashboard invitations only, independent of cleanup state. Existing status, readability, grouping, and actions MUST remain intact.

### Key Entities *(include if feature involves data)*

- **Invitation**: A guest invitation with a creation time, a source (add-on, dashboard, or unknown for older invitations), and zero or more associated devices.
- **Auto-cleaning preference**: One on/off setting and two independently managed age delays, one for each known source.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In a healthy instance, 100% of eligible test invitations are absent on refresh after the first check at or after their own threshold, with zero premature age-based removals when either delay is shorter.
- **SC-002**: Across startup and two scheduled checks, age-based cleanup removes zero linked or unknown-source invitations and revokes zero devices' access.
- **SC-003**: Upgrade checks preserve the previous switch and add-on delay in all fixtures and initialize the dashboard delay only in enabled fixtures; subsequent edits never reinitialize it.
- **SC-004**: In a mixed-source overview, 100% of dashboard cards and zero other cards have the lighter treatment and source label. At least 90% of administrators in a usability check can locate both delays and identify a dashboard invitation within one minute.

## Assumptions

- The second time is an age threshold, not a second daily run time. Both delays share the existing cleanup cadence.
- "Empty" means no associated device, regardless of prior uses or device activity.
- No historical source is guessed and no guest-facing behavior, independent cleanup switch, or run-now control is added.
