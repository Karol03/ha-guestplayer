# Feature Specification: Admin Invitation Management

**Feature Branch**: `002-admin-invitation-management`

**Created**: 2026-12-16

**Status**: Draft

**Input**: User description: "Implement admin site. Admin has two lists: 1. all devices [Name, Key, Invitation] and option to deactivate the device, 2. list of invitations with status active/inactive, start - end date, and usage - usage limit with option to deactivate an active invitation.
Admin can also generate invitation token. They must enter: start date [not earlier than now], end date [max 1 year ahead], usage limit [max 16], privilages [selectable checkboxes: stop, forward, volume, queuing, queue visibility, queue operations].
Invitation token is 64 bytes, cryptographically secure random base64 string. When generate pressed token appears as QR code and text below the code."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Review and deactivate devices (Priority: P1)

An authenticated administrator views all registered devices and can identify each device by name, key, and its associated invitation. The administrator can deactivate a device when access must be revoked.

**Why this priority**: Device access is the primary operational control for preventing an individual device from using the service.

**Independent Test**: Seed devices with different names, keys, and invitations, then verify the administrator can view every record and deactivate one device without changing the other records.

**Acceptance Scenarios**:

1. **Given** the administrator opens the device management page, **When** devices exist, **Then** the page shows every device with its name, key, invitation, and current device state.
2. **Given** an active device is listed, **When** the administrator chooses to deactivate it and confirms, **Then** the device becomes inactive and can no longer use the service.
3. **Given** no devices exist, **When** the administrator opens the device management page, **Then** the page clearly indicates that no devices are registered.

---

### User Story 2 - Review and deactivate invitations (Priority: P1)

An authenticated administrator reviews invitations by status, validity period, and usage, and can deactivate an active invitation before its normal expiration or usage limit.

**Why this priority**: Invitation control lets the administrator manage shared access and immediately stop an invitation from authorizing additional devices.

**Independent Test**: Create invitations in active, expired, exhausted, and manually deactivated states, then verify their displayed status and deactivate an active invitation.

**Acceptance Scenarios**:

1. **Given** invitations exist, **When** the administrator opens the invitation management page, **Then** each invitation shows whether it is active or inactive, its start and end date, and usage versus usage limit.
2. **Given** an active invitation exists, **When** the administrator deactivates it and confirms, **Then** the invitation becomes inactive and cannot authorize additional devices.
3. **Given** an invitation has reached its usage limit or end date, **When** the administrator views it, **Then** it is shown as inactive and cannot be activated through this feature.
4. **Given** no invitations exist, **When** the administrator opens the invitation management page, **Then** the page clearly indicates that no invitations are available.

---

### User Story 3 - Generate an invitation token (Priority: P1)

An authenticated administrator creates an invitation by entering its validity dates, usage limit, and device privileges. After successful generation, the administrator receives both a QR code and the token text to share with invited users.

**Why this priority**: Token generation is the entry point for granting controlled access to new devices.

**Independent Test**: Submit valid invitation details, verify a token is generated and displayed in both formats, and submit invalid boundary values to verify they are rejected.

**Acceptance Scenarios**:

1. **Given** the administrator opens the invitation generator, **When** they enter a start date at or after the current time, an end date no more than one year after the current time, a usage limit from 1 through 16, and any selected privileges, **Then** the invitation is created successfully.
2. **Given** the administrator submits a start date earlier than the current time, **When** generation is requested, **Then** the invitation is not created and a clear validation message identifies the invalid start date.
3. **Given** the administrator submits an end date more than one year ahead of the current time or not after the start date, **When** generation is requested, **Then** the invitation is not created and a clear validation message identifies the invalid date range.
4. **Given** the administrator submits a usage limit greater than 16 or less than 1, **When** generation is requested, **Then** the invitation is not created and a clear validation message identifies the allowed range.
5. **Given** valid invitation details are submitted, **When** generation succeeds, **Then** the resulting token is a cryptographically secure random value containing 64 bytes before base64 encoding, and the token is displayed as a QR code with the text shown below it.
6. **Given** token generation fails, **When** the administrator submits valid details, **Then** no invitation is presented as successfully created and the administrator receives an actionable error message.

### Edge Cases

- A start date exactly equal to the current time is accepted, subject to normal time precision and validation behavior.
- An end date exactly one year from the current time is accepted; an end date beyond that boundary is rejected.
- An end date equal to or earlier than the start date is rejected.
- A usage limit of 1 and 16 is accepted; zero, negative values, and values above 16 are rejected.
- An invitation with no privileges selected is valid and grants no listed privileges.
- Repeated generation requests create separate tokens; a token is never reused for a different invitation.
- Deactivating an already inactive device or invitation does not reactivate it and does not alter its historical usage information.
- Sensitive token values are not exposed in device or invitation list fields beyond the token representation required for the administrator's generated-token result.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST restrict the admin site and all device and invitation management actions to authenticated administrators.
- **FR-001a**: The admin site MUST be reachable only through the authenticated Home Assistant panel/ingress path and MUST NOT be directly exposed to the public internet.
- **FR-002**: The system MUST provide a device list containing every registered device with its name, key, associated invitation, and active/inactive state.
- **FR-003**: The system MUST allow an administrator to deactivate an active device after an explicit confirmation.
- **FR-004**: A deactivated device MUST be prevented from using the service while retaining its record for administrative review.
- **FR-005**: The system MUST provide an invitation list containing every invitation with active/inactive status, start date, end date, usage count, and usage limit.
- **FR-006**: The system MUST calculate an invitation as inactive when it has been manually deactivated, has reached its end date, or has reached its usage limit.
- **FR-007**: The system MUST allow an administrator to deactivate an active invitation after an explicit confirmation.
- **FR-008**: A deactivated invitation MUST be prevented from authorizing additional devices while retaining its record and usage information.
- **FR-009**: The system MUST provide an invitation form with start date, end date, usage limit, and selectable privileges for stop, forward, volume, queuing, queue visibility, and queue operations.
- **FR-010**: The system MUST reject a start date earlier than the current time.
- **FR-011**: The system MUST reject an end date later than one year after the current time and MUST reject an end date that is not after the start date.
- **FR-012**: The system MUST accept usage limits from 1 through 16 inclusive and reject all other values.
- **FR-013**: The system MUST generate each invitation token using 64 bytes of cryptographically secure random data and encode the result as a base64 string.
- **FR-014**: The system MUST associate each generated token with the submitted validity period, usage limit, and selected privileges.
- **FR-015**: After successful generation, the system MUST display the invitation token as a scannable QR code and as text below the QR code.
- **FR-016**: The system MUST not display a success result or token when invitation validation or generation fails.
- **FR-017**: The system MUST provide clear empty states and actionable validation or operation errors for device, invitation, and token-management actions.

### Key Entities

- **Device**: A registered playback client, identified by a name and key, associated with the invitation used to register it, and having an active or inactive state.
- **Invitation**: A time- and usage-bounded authorization record with a generated token, active or inactive status, start and end dates, usage count, usage limit, and selected privileges.
- **Privilege**: A permission granted by an invitation: stop, forward, volume, queuing, queue visibility, or queue operations.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An administrator can locate a specific device or invitation and initiate its deactivation within 30 seconds of opening the management page.
- **SC-002**: At least 95% of valid invitation-generation attempts produce a visible QR code and matching text token within 5 seconds.
- **SC-003**: 100% of tested invalid date and usage-limit boundary inputs are rejected with an actionable validation message.
- **SC-004**: 100% of tested deactivated devices and invitations are denied the access controlled by their respective record on the next access attempt.
- **SC-005**: In usability acceptance testing, at least 90% of administrators can generate a valid invitation and identify both token representations without assistance.

## Assumptions

- The existing product already provides administrator authentication and authorization; this feature reuses it rather than defining a new login flow.
- The admin UI is opened from the authenticated Home Assistant panel through ingress; direct public-internet access is not a supported deployment path.
- Invitation status is derived from manual deactivation, the validity window, and usage consumption; inactive invitations remain visible for audit and administration.
- Usage counts represent successful device authorizations made with an invitation and are not reset by viewing or editing administrative lists.
- Dates are entered and displayed using the product's existing date and time conventions, with comparisons made against the current system time.
- The QR code encodes the exact generated token text so it can be transferred without transcription.
- Device deactivation affects only the selected device; invitation deactivation affects future use of the invitation and does not automatically delete associated device records.
- Selecting no privileges is a valid invitation configuration and grants no listed privileges.
- Mobile and non-administrative user interfaces are outside the scope of this feature.
