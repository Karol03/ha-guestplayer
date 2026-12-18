# Feature Specification: Update Admin Panel GUI

**Feature Branch**: Not created; drafted on `master`

**Created**: 2026-12-18

**Status**: Draft

**Input**: User description: "Update admin panel GUI"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Find an invitation and its devices (Priority: P1)

As a Home Assistant administrator, I want to see devices grouped under the invitation they joined through so I can identify the right guest device without comparing separate lists.

**Why this priority**: Seeing the relationship at a glance is the main benefit of the redesign.

**Independent Test**: Open the panel with two invitations, mixed device states, and a legacy device with no matching invitation. Identify a device's invitation and distinguish two devices with the same name.

**Acceptance Scenarios**:

1. **Given** two invitations with joined devices, **When** the administrator opens the panel, **Then** each invitation summary shows its validity window, status, and recorded usage against its limit, and each associated device appears only under its own invitation.
2. **Given** similarly named devices, **When** the administrator opens a device's details, **Then** the panel shows its reported identity, access state, local join time, key identifier, and invitation association when known.
3. **Given** an invitation with no devices and a device with no matching invitation, **When** the panel loads, **Then** the unused invitation shows an empty state and the unmatched device remains accessible in a separately labeled group.
4. **Given** an invitation with permissions, **When** the administrator opens its details, **Then** its identifier, validity window, status, usage, and granted permissions are visible.
5. **Given** a narrow Home Assistant view or keyboard-only navigation, **When** the administrator navigates the panel and opens or dismisses details, **Then** content fits without horizontal scrolling, controls have visible focus, and focus returns to the opener on dismissal if it still exists.

### User Story 2 - Create and share an invitation (Priority: P2)

As an administrator, I want to create and share an invitation from the same overview so I can onboard guests without leaving the panel.

**Why this priority**: Sharing a working invitation is the primary way to grant guest access.

**Independent Test**: Start with no invitations, submit invalid values and correct them, then open the resulting link or scan its QR code on a test guest device.

**Acceptance Scenarios**:

1. **Given** an empty invitation list, **When** the administrator opens the panel, **Then** the empty state and a labeled **New invitation** action are visible.
2. **Given** the creation form, **When** the administrator submits an invalid date range, usage limit, or permission selection, **Then** no invitation is created and the panel explains what to correct without discarding the entered values.
3. **Given** valid invitation settings, **When** creation succeeds, **Then** the new invitation appears in the overview and the administrator can copy the generated link and token or scan a QR code for the same link.
4. **Given** creation succeeds but the QR code cannot be shown, **When** the result is displayed, **Then** the panel explains the failure and the link and token remain available.

### User Story 3 - Manage guest access and check service health (Priority: P3)

As an administrator, I want access controls beside the items they affect and a quick health summary, so I can act on the right invitation or device and tell whether GuestPlayer is available.

**Why this priority**: The redesign must keep existing administration actions discoverable without crowding the overview.

**Independent Test**: Open the health details, cancel and confirm item-level access actions, then change guest-player availability and reload to verify the saved state.

**Acceptance Scenarios**:

1. **Given** an active device, **When** the administrator requests deactivation, **Then** cancellation leaves it unchanged and confirmation updates only the selected device to deactivated after success.
2. **Given** an invitation with joined devices that is eligible for deletion, **When** the administrator requests deletion, **Then** the confirmation explains that the invitation and its devices will be permanently removed; cancellation leaves them unchanged and success removes only that invitation and its devices.
3. **Given** a saved guest-player setting, **When** the administrator changes it, **Then** the panel shows the confirmed new setting after success and after reload; on failure it reports the error and retains the last confirmed state.
4. **Given** healthy, degraded, or unavailable service information, **When** the administrator checks health, **Then** the summary distinguishes those states without relying on color alone and opens available details.
5. **Given** a non-administrator or a visitor arriving through the public guest address, **When** they try to open the administration panel, **Then** the refreshed panel does not grant access or reveal administration data.
6. **Given** an active invitation, **When** the administrator confirms deactivation, **Then** new devices cannot join, existing devices keep access under the existing expiry and revocation rules, and the invitation is removed if no devices joined.

### Edge Cases

- Invitation status distinguishes scheduled, active, full, expired, and inactive records where present. Recorded usage is not reduced just because one device is deactivated.
- Missing device model or browser information does not prevent the administrator from identifying the record by its key or opening its details. Older device labels remain readable.
- Loading is distinct from an empty list. If the overview cannot be loaded, the panel explains the error and offers a retry rather than implying there are no records.
- While a change is pending, repeat submission of that change is prevented. If creation, deactivation, or deletion fails, the panel reports the error without presenting it as saved.
- Unavailable health data does not by itself imply the invitation and device lists are empty or unavailable.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The panel MUST present an invitation-first overview showing each invitation's local validity window, status, and recorded usage against its limit, with every associated device listed only under that invitation. Unmatched devices MUST remain visible in a separately labeled group.
- **FR-002**: The panel MUST let administrators open invitation details showing its identifier, validity window, status, usage, and permissions, and device details showing its reported identity, access state, local join time, key identifier, and invitation association when known.
- **FR-003**: The overview MUST offer one prominent **New invitation** action and a form for start, end, usage limit, and permissions. It MUST preserve existing defaults and validation, including a limit of 1–16 and at least one explicitly selected permission, and retain input when reporting validation errors.
- **FR-004**: After successful creation, the panel MUST show the new invitation in the overview and provide its shareable link, copyable token, and a QR code representing the same link. A QR display failure MUST NOT hide the link or token. Invitation secrets MUST NOT be displayed in the overview or details of existing invitations.
- **FR-005**: The panel MUST preserve the existing actions for deactivating an active device, deactivating an active invitation, and permanently deleting an eligible invitation with its devices. Confirmations MUST identify the target and explain the effect, distinguishing an invitation that stops accepting new devices from one that is permanently deleted. Cancellation MUST leave records unchanged. Deactivated devices MUST remain identifiable while their invitation exists; device deactivation MUST NOT restore invitation capacity.
- **FR-006**: The panel MUST provide a labeled health summary and on-demand details, distinguish healthy, degraded, and unavailable states in text, and show health unavailability independently of the invitation overview.
- **FR-007**: The panel MUST provide a clearly labeled guest-player switch that reflects the saved setting, reports save errors, and does not display an unconfirmed setting as saved.
- **FR-008**: The panel MUST distinguish loading, empty, pending, success, and error states where relevant; offer a retry for an overview load failure; and prevent duplicate submissions while changes are pending.
- **FR-009**: The panel MUST support keyboard operation, visible focus, and status text that does not depend on color. Dialogs MUST be dismissible with the keyboard and restore focus to the opener or, if removed, a remaining relevant control. The overview and dialogs MUST remain usable without horizontal scrolling at viewport widths of 320 pixels and wider.
- **FR-010**: The refresh MUST preserve existing Home Assistant administrator access rules, invitation and device access semantics, and existing records. No administrative action or data may become available through the public guest address.

### Key Entities *(include if feature involves data)*

- **Invitation**: A grant of guest access with an identifier, validity window, recorded usage, usage limit, permissions, and status. An invitation may have zero or more registered devices.
- **Registered device**: A joined guest session identified by a reported device label, available platform and browser details, a key identifier, first join time, access state, and an invitation association when known.
- **Service health**: The reported operational state and available diagnostics for GuestPlayer and its Music Assistant connection.
- **Guest-player availability**: The saved setting that controls whether guests can use the player.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: At least 4 of 5 representative testers correctly identify a specified device and its invitation within 30 seconds, without assistance, in a fixture with at least two invitations and duplicate device labels.
- **SC-002**: At least 4 of 5 representative testers create and share an invitation with a test guest within 2 minutes, without assistance, in an installation already configured for sharing. For every successful attempt, the link and QR code lead to the same invitation.
- **SC-003**: All primary scenarios are completable by keyboard alone at both 320-pixel and desktop viewport widths, with no horizontal scrolling or controls that depend on color alone for meaning.
- **SC-004**: In all acceptance cases covering canceled or failed changes, the panel does not show the change as saved; in all successful cases, a reload confirms the saved change.

## Assumptions

- The local admin-panel sketch is the visual reference for the compact grouped overview, contextual dialogs, health control, and guest-player switch. Its sample data, mock form defaults, and device unblocking action are not requirements.
- This is a refresh for existing Home Assistant administrators. Guest-player screens, authorization policy, new permissions, device reactivation, and changes to invitation limits or access rules are out of scope.
- The panel uses existing administration data and services. Creating a working share link still depends on a valid configured public guest-player address.
