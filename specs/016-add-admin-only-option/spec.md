# Feature Specification: Add Admin Only Option

**Feature Branch**: `master` (no feature branch created)

**Created**: 2026-12-18

**Status**: Draft

**Input**: "Add the boolean option 'Admin only' to the add-on." Clarification: "If option is set only admin account can use the admin panel, otherwise any logged HA user can do it."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Keep the panel restricted to administrators (Priority: P1)

As a Home Assistant administrator, I want **Admin only** enabled by default so installing or upgrading GuestPlayer does not widen access to its admin panel.

**Why this priority**: Existing installations must keep their current access policy until an administrator explicitly changes it.

**Independent Test**: Start with the option omitted and with it explicitly on; try to open and use the panel as an allowed administrator, an administrator excluded by the current allow-list, and a regular Home Assistant user.

**Acceptance Scenarios**:

1. **Given** the option is omitted or on, **When** an allowed Home Assistant administrator opens GuestPlayer, **Then** they can use the admin panel as before.
2. **Given** the option is omitted or on, **When** a regular user or an administrator excluded by the allow-list tries to open or use the panel, **Then** access is denied.

---

### User Story 2 - Let signed-in users manage guest access (Priority: P2)

As a Home Assistant administrator, I want to turn **Admin only** off so any signed-in Home Assistant user can use the panel to manage guest invitations and devices without becoming a Home Assistant administrator.

**Why this priority**: An administrator can delegate day-to-day GuestPlayer management without granting broader Home Assistant privileges.

**Independent Test**: Turn the option off, restart, and use the panel from a regular account. Turn it back on and restart to verify that the previous restriction returns.

**Acceptance Scenarios**:

1. **Given** the option is off and the add-on has restarted, **When** any signed-in user opens GuestPlayer through Home Assistant, **Then** they can use the panel and its normal controls, regardless of whether their account is on the existing administrator allow-list.
2. **Given** the option is off, **When** someone who is not signed in tries to reach the panel, **Then** access is denied.
3. **Given** the option has been turned back on and the add-on restarted, **When** a regular user tries to use the panel again, **Then** access is denied and the saved administrator allow-list still applies.
4. **Given** the option is off, **When** a signed-in user who does not meet the existing administrator policy tries to change the administrator allow-list or use an administrator-only maintenance operation, **Then** the action is denied.

### Edge Cases

- An invalid option value does not enable all-user access. In restricted mode, an invalid or missing administrator allow-list continues to deny access.
- The panel still requires a trusted Home Assistant login and a supported Home Assistant installation in both modes. A previously open panel does not keep access after a restart that restricts its user.
- The separately published guest player and existing invitations and devices continue to follow their existing rules in both modes.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The add-on configuration MUST provide a boolean option labeled **Admin only**. It MUST default to on, and an absent or invalid value MUST NOT broaden access.
- **FR-002**: The add-on MUST apply the configured value on restart and enforce it on both opening the panel and using its controls.
- **FR-003**: When on, the add-on MUST enforce its existing administrator policy, including any saved allow-list.
- **FR-004**: When explicitly off, any signed-in Home Assistant user MUST be able to use the panel's normal controls, including managing invitations and devices and changing guest player settings. The add-on MUST still deny requests without verified Home Assistant identity and MUST NOT expose the panel on the public guest address.
- **FR-005**: Changing the option MUST NOT rewrite the existing administrator allow-list or change how the public guest player, invitations, or registered devices work.
- **FR-006**: Changing the administrator allow-list and using maintenance operations outside the panel's normal controls MUST continue to require the existing administrator authorization, even when **Admin only** is off.
- **FR-007**: The add-on documentation MUST explain the default, restart requirement, delegated permissions, and where eligible users can open the panel. It MUST distinguish a visible sidebar entry from permission to use the panel.

### Key Entities *(include if feature involves data)*

- **Admin only**: The add-on's on/off policy for normal panel use.
- **Signed-in Home Assistant user**: A user whose identity and role are verified by Home Assistant.
- **Administrator allow-list**: The existing optional restriction on which verified administrators can use restricted functions.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With the option on or omitted, the allowed administrator can open the panel and manage an invitation, while a regular user and an excluded administrator can do neither.
- **SC-002**: With the option off, both an administrator and a regular signed-in user can open the panel, manage an invitation and device, and change a guest player setting; a signed-out user can do none of these.
- **SC-003**: After switching back on, the original allowed and denied roles are restored without changing any saved access settings. In both modes, the same authorized guest can still use the public player and the same unauthorized guest cannot.

## Assumptions

- The unspecified default is on to preserve existing access on upgrade. Turning it off delegates normal panel functions, not Home Assistant administration or GuestPlayer maintenance.
- The existing **Guest player** setting remains independent. Ordinary panel use includes the dashboard invitation controls when accessed through a supported Home Assistant session.
