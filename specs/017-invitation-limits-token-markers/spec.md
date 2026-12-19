# Feature Specification: Invitation Limits and Token Markers

**Feature Branch**: `master` (no feature branch created)

**Created**: 2026-12-18

**Status**: Draft

**Input**: User description: "Set maximum devices per invitation to 32. Set maximum number of groups to 16. Assign each access token a unique color-sign combination."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Invite up to 32 devices per group (Priority: P1)

As an invitation manager, I can set an invitation's device allowance to as many as 32 so one invitation can cover a larger gathering.

**Why this priority**: The allowance determines how many guests can join through a shared invitation.

**Independent Test**: Create a manual invitation with an allowance of 32 and repeat with a dashboard-generated invitation. Redeem each with distinct devices through the limit.

**Acceptance Scenarios**:

1. **Given** a free invitation group slot and otherwise valid settings, **When** a manager sets the allowance to 32 for a manual or dashboard invitation, **Then** that invitation can admit 32 distinct devices.
2. **Given** an allowance below 1 or above 32, **When** the manager creates a manual invitation or saves dashboard invitation settings, **Then** the submission is rejected with a message stating the allowed range.
3. **Given** a valid invitation whose configured allowance has been consumed, **When** another device tries to join, **Then** no additional device is registered and existing sessions are unaffected.

---

### User Story 2 - Keep the invitation overview to 16 groups (Priority: P1)

As an invitation manager, I can manage up to 16 invitation groups and tell when I need to remove one before creating another.

**Why this priority**: A common cap prevents either invitation creation path from growing the overview beyond its intended size.

**Independent Test**: Create a mix of 16 manual and dashboard invitations, attempt creation through both paths, then remove one through existing invitation management and create a replacement.

**Acceptance Scenarios**:

1. **Given** 15 retained invitation groups, **When** a valid manual or dashboard creation request succeeds, **Then** the overview holds 16 invitation groups.
2. **Given** 16 retained invitation groups, **When** either path tries to create an invitation, **Then** no invitation or share link is generated and the manager is told that the group limit was reached.
3. **Given** the installation is at the limit, **When** an invitation is permanently removed through existing management or cleanup, **Then** a later valid creation can use the freed slot.

---

### User Story 3 - Distinguish devices by their token markers (Priority: P2)

As an invitation manager, I can tell devices apart in the overview, even if they have the same name, by looking at the color and sign associated with each device's access token.

**Why this priority**: A stable visual identifier helps managers select the intended device without revealing its secret token.

**Independent Test**: Register identically named devices under the same and different invitations, then verify that each has a different marker that stays with the same device after reopening the overview.

**Acceptance Scenarios**:

1. **Given** separate registered devices with the same name, **When** a manager views their device tiles, **Then** every tile shows its token's distinct color-sign pair, including across groups.
2. **Given** a device already has a marker, **When** its session is reopened or its record becomes inactive but remains visible, **Then** the marker stays the same and is not assigned to a different retained token.
3. **Given** access tokens already exist before the change, **When** the manager opens the upgraded overview, **Then** each retained device record for an access token has a distinct marker without requiring guests to rejoin.

---

### User Story 4 - See guest marks on queue entries (Priority: P2)

As a guest who can view the queue, I can see the contributor's marker next to a track when GuestPlayer can match the entry to a successful guest addition.

**Why this priority**: Marks help guests recognize their contributions without changing how they read or interact with the queue.

**Independent Test**: Add a track as a guest to a stable queue, move the entry, and verify that the same mark follows it while the title and artist typography remain unchanged.

**Acceptance Scenarios**:

1. **Given** an acknowledged guest addition with a matching new queue entry, **When** a guest with queue visibility sees that entry, **Then** it shows the contributor's assigned marker and keeps the original title and artist typography.
2. **Given** an entry with no known contributor or an observably ambiguous match, **When** the queue is shown, **Then** the entry is unmarked.
3. **Given** two marked entries, **When** the queue is reordered, **Then** each mark follows its original entry, regardless of title or position.

### Edge Cases

- At 31 used slots on an invitation configured for 32, simultaneous redemption attempts by different devices can add at most one device. At 15 groups, simultaneous creation attempts can add at most one group.
- Limits below 32 still apply. Reopening an existing session does not consume another slot; deactivating a device does not restore an invitation use.
- If an installation already has more than 16 retained groups, they remain visible and manageable. New creation stays blocked until fewer than 16 groups remain.
- Inactive records and the unmatched-device section still show markers for their retained access-token records and participate in marker uniqueness. The unmatched-device section does not take an invitation group slot.
- Before upgrading an installation with more than 512 retained access tokens, an administrator must reduce that count on the old version. If an upgrade is attempted anyway, it stops without deleting data and reports how to recover.
- If all 512 pairs are already assigned (including to unmatched records), new registrations fail without consuming an invitation use. Existing sessions are unaffected.
- An identical external queue addition made concurrently with a guest add is not always distinguishable. Queue markers are best-effort visual cues, not an audit trail.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: GuestPlayer MUST offer and enforce a device allowance of 1 through 32 for manual and dashboard-generated invitations. It MUST reject invalid allowances with a message identifying the valid range.
- **FR-002**: GuestPlayer MUST reject new device redemptions once the invitation's configured allowance is consumed, including during simultaneous redemption attempts. Existing session and deactivation behavior MUST remain unchanged.
- **FR-003**: GuestPlayer MUST enforce one shared cap of 16 retained invitation groups across all creation paths, including simultaneous requests. At or above the cap it MUST reject creation without generating a shareable invitation and explain the limit.
- **FR-004**: A retained invitation MUST count as one group whether empty, scheduled, active, full, expired, or deactivated. Permanent removal MUST free that group's slot. Upgrading MUST NOT remove existing groups or block their management.
- **FR-005**: GuestPlayer MUST assign each newly issued and existing retained access token one stable marker made of a color and a visible sign. No two retained access tokens in the same installation may share the same pair, even when issued concurrently. A marker MAY be reassigned only after its previous token's record is permanently removed.
- **FR-006**: The admin overview MUST display the marker on its associated device tile without exposing the secret token or relying on color alone to convey that a marker is present. Markers MUST NOT change authentication, privileges, expiry, or revocation.
- **FR-007**: GuestPlayer MUST use only the 512 combinations of the specified 16 colors and 32 signs. It MUST NOT assign duplicate pairs, silently discard records during an upgrade, or consume an invitation use if no pair is available.
- **FR-008**: The guest queue MUST show the contributor's assigned marker for entries matched on a best-effort basis to an acknowledged guest addition, and omit it when attribution is unknown, observably ambiguous, or the contributor's record is no longer retained. Existing queue permissions, controls, and typography MUST remain unchanged.
- **FR-009**: Each displayed sign MUST use its supplied handwritten stroke shape and assigned color in a 32 by 24 pixel slot, without a background, border, shadow, gradient, or replacement icon.

### Key Entities *(include if feature involves data)*

- **Invitation group**: The overview entry for one invitation, including its associated devices, allowance, and recorded usage.
- **Access token**: A secret credential issued to one registered device. Its marker is separate from the credential.
- **Color-sign marker**: A visible pair assigned to a retained access token and used to identify its device in the admin overview.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In both invitation flows, an otherwise valid invitation configured for 32 admits its 32nd distinct device and rejects the 33rd. In checks with lower limits, the first device above the chosen limit is rejected.
- **SC-002**: Managers can create a 16th invitation group but not a 17th, regardless of creation flow. Removing one group at the cap allows exactly one replacement, even when multiple requests arrive together.
- **SC-003**: With 16 groups of 32 registered devices, all 512 device tiles display distinct markers. Existing markers remain unchanged after reopening the overview, and no secret access token is visible on a tile.
- **SC-004**: In a walkthrough with two identically named devices, a manager given a target marker can select the matching tile on the first attempt without opening either device's details.
- **SC-005**: In a stable queue, a matched new entry shows the same marker as its contributor's device tile, including after reordering. Known external and ambiguous additions display no marker.

## Assumptions

- "Groups" means the existing invitation groups in one GuestPlayer installation, not Home Assistant user groups, Music Assistant player groups, or the unmatched-device section.
- A group remains visible and counts until permanently removed. Existing invitation lifecycle, removal permissions, and cleanup rules are otherwise unchanged.
- Individual colors and signs may recur; the pair is unique across all retained access tokens in one installation, not merely within an invitation. The [marker catalog](contracts/marker-catalog.md) defines the supplied colors and fixed sign identities.
- Queue attribution is best-effort and need not be reconstructed after GuestPlayer restarts. It does not expose a credential or determine permissions.
