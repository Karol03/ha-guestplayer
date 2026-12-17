# Feature Specification: Readable Invited Device Information

**Feature Branch**: `master` (no feature branch created)

**Created**: 2026-12-17

**Status**: Draft

**Input**: User description: "Improve information about device when new device log-in with the /invitation."

**Planning refinement**: Show the reported model and a system/browser version summary on two lines in Name, and the original join time in a separate Joined column.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Recognize a newly joined device (Priority: P1)

As an administrator, I want to see a readable description of each device that joins through an invitation so I can tell which device just joined and manage its access without decoding a technical string.

**Why this priority**: Device identification is the main reason for the change, particularly when several guests use the same invitation.

**Independent Test**: Redeem one invitation from two fresh browser sessions with known device characteristics, then open the administrator's Devices list and match each guest to the correct entry.

**Acceptance Scenarios**:

1. **Given** a fresh session reports model `Pixel 8`, system `Android 15`, and browser `Chrome 131.0.6778.81`, **When** the guest joins through `/invitation` and the administrator opens or reloads Devices, **Then** Name shows `Pixel 8` on the first line and `Android 15 · Chrome 131.0.6778.81` on the second, and Joined shows the original join time (for example, `09:05 17-12-2026`), alongside the existing invitation reference, key, and status.
2. **Given** two separate sessions with identical reported device characteristics use the same invitation, **When** the administrator views both entries, **Then** the summaries may match but the entries have distinct keys, and deactivating one leaves the other active.
3. **Given** a registered guest reopens the same invitation from a still-recognized session, **When** the guest returns to the player, **Then** no duplicate device is shown, the original join time remains unchanged, and the invitation's usage count is unchanged.

### User Story 2 - Understand incomplete device information (Priority: P2)

As an administrator, I want an honest fallback when a device cannot be identified fully so I can still see that it joined and manage its access.

**Why this priority**: Browsers may withhold or limit device information, but that should not block guests or make their entries unusable.

**Independent Test**: Redeem valid invitations from sessions that provide partial or no recognizable device information, then inspect the resulting entries as an administrator.

**Acceptance Scenarios**:

1. **Given** a browser without model support reports identifiable Safari and iOS versions, **When** the guest joins successfully, **Then** Name shows `Unknown` on its first line and the recognized system and browser details on its second line.
2. **Given** the joining session supplies no usable device information, **When** it redeems a valid invitation, **Then** the guest reaches the player and Name shows `Unknown` over `Unknown · Unknown`, with the join time, key, invitation reference, and status still visible.
3. **Given** an invited device predates the feature, **When** the administrator opens Devices, **Then** its existing label, invitation reference, key, status, and deactivation behavior are preserved, and Joined shows its original registration time if available.

### Edge Cases

- An invalid, expired, or exhausted invitation follows the existing access rules and creates no device entry when redemption is rejected.
- Unrecognized or misleading device details are not proof of identity. New entries never display raw technical identification strings, even if they contain arbitrary text.
- An invitation opened in a different browser or profile can represent a separate registered device even when it runs on the same physical hardware; existing registration rules determine whether it is new.
- A known system or browser with no reliable version is shown by name alone. An entry without a known invitation join time shows a dash instead of a fabricated timestamp.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: For a newly registered invited device, the administrator's Devices list MUST show the reported model on the first line of Name and `System <version> · Browser <version>` on the second, substituting the recognizable system and browser names and any available reliable versions.
- **FR-002**: A separate Joined column MUST show the original invitation join time as `HH:MM dd-mm-yyyy`, using zero-padded 24-hour time in the administrator's browser time zone. The summary and join time MUST be available on the first Devices load after joining; the existing key, invitation reference, status, and deactivation control MUST remain available under the same conditions as before.
- **FR-003**: The system MUST show `Unknown` when the model is not reported or usable, including browsers that do not support model reporting. It MUST NOT guess a model from other details. Each unrecognized system or browser MUST show `Unknown`; recognized names without reliable versions MUST remain visible without a version. New entries MUST NOT display raw technical identification strings.
- **FR-004**: Collection and display of these details MUST NOT change or delay successful joining by requiring guest input or extra steps. Missing device details MUST NOT prevent a valid join. Existing invitation eligibility, usage limits, and recognized-session reuse MUST remain unchanged; rejected redemptions MUST NOT create device entries.
- **FR-005**: The new device summaries MUST be visible only to authorized administrators and MUST NOT include network addresses, location, hardware identifiers, or guest names. Summaries MUST NOT be used as evidence of identity or to change access privileges.
- **FR-006**: Existing device entries MUST retain their labels and remain manageable without requiring a new invitation login. Joined MUST show the recorded original time for historical invited devices when known and a dash when an invitation join time is not known. Two distinct registrations with matching summaries MUST remain separately manageable using their existing device keys.

### Key Entities *(include if feature involves data)*

- **Invited device**: A registered guest browser session associated with an invitation, an existing device key, an initial join time, and an access status.
- **Device summary**: A best-effort description of a newly registered invited device consisting of the reported model, operating system name and version, and browser name and version. It describes the reported environment, not the guest's identity.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: On the first administrator list load after test joins with complete and partial device details, all new entries show the expected two-line Name and a zero-padded Joined timestamp representing the original registration minute in the administrator's time zone.
- **SC-002**: All valid test joins with partial, missing, or unrecognized device details reach the player without extra guest actions and show the specified fallbacks on the first administrator list load.
- **SC-003**: At least 4 of 5 administrators in a usability check correctly identify the target entry among three newly joined devices with different summaries within 30 seconds, without opening a separate view or interpreting a raw technical string.
- **SC-004**: In acceptance tests, no guest or unauthenticated viewer can see the new device summaries, and no rejected redemption or reuse of a recognized session for the same invitation produces an extra entry.

## Assumptions

- The intended audience is Home Assistant administrators using the existing Devices list, not guests using the invitation page.
- Device descriptions use only information the joining browser makes available; a reported model is not a verified hardware identity. Device type classification, personal details, and device fingerprinting are out of scope.
- Better device information applies to future registrations only. Historical records are not relabeled, and invitation and device lifecycle rules are unchanged.
