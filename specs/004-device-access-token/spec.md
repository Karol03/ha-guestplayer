# Feature Specification: Device Access Token

**Feature Branch**: `004-device-access-token`

**Created**: 2026-12-16

**Status**: Draft

**Input**: User description: "Implement access token generation that allow user to use player."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Redeem an invitation for an access token (Priority: P1)

An invited guest opens the player with a valid invitation token (for example by scanning its QR code) and supplies a device name. The system registers the device and issues an access token that the device keeps and uses from then on to use the player.

**Why this priority**: Without an access token, no invited guest can use the player; this is the core entry point to the product.

**Independent Test**: Create a valid invitation, redeem it with a device name, and verify an access token is returned and the device appears as registered under that invitation.

**Acceptance Scenarios**:

1. **Given** an active invitation within its validity period and below its usage limit, **When** a guest redeems it with a device name, **Then** a new device is registered, the invitation usage count increases by one, and a unique access token is issued.
2. **Given** an invitation that is unknown, expired, not yet started, exhausted, or deactivated, **When** a guest tries to redeem it, **Then** no device is registered, no token is issued, and a clear generic error message is shown.
3. **Given** the same invitation token is submitted concurrently when only one use remains, **When** both requests are processed, **Then** exactly one succeeds.
4. **Given** the issued access token, **When** the response is delivered, **Then** the token is shown only at issuance and cannot be retrieved again later.

---

### User Story 2 - Use the player with an access token (Priority: P1)

A registered device presents its access token to use the player. The token grants exactly the privileges (stop, forward, volume, queuing, queue visibility, queue operations) defined by the invitation it was issued from.

**Why this priority**: The token is only valuable if it controls who may use the player and what they may do.

**Independent Test**: Issue tokens from invitations with different privileges and verify each device can perform only its permitted actions, while requests without a valid token are refused.

**Acceptance Scenarios**:

1. **Given** a device holding a valid access token, **When** it performs an action covered by its privileges, **Then** the action is allowed.
2. **Given** a device holding a valid access token, **When** it performs an action not covered by its privileges, **Then** the action is refused with a clear message.
3. **Given** a request with a missing, malformed, or unknown token, **When** it attempts to use the player, **Then** access is refused.

---

### User Story 3 - Revocation and expiry take effect (Priority: P2)

Access stops when the administrator deactivates the device or its invitation, or when the invitation validity period ends.

**Why this priority**: Administrators must be able to rely on revocation to control shared access.

**Independent Test**: Issue a token, deactivate the device (and separately the invitation), and verify the next use of the token is refused.

**Acceptance Scenarios**:

1. **Given** a device with a valid token, **When** the administrator deactivates the device, **Then** the token no longer grants access.
2. **Given** a device with a valid token, **When** its invitation is deactivated or reaches its end date, **Then** the token no longer grants access.
3. **Given** a refused token, **When** the guest returns to the player, **Then** they are told access ended and may redeem a new invitation.

### Edge Cases

- Redeeming with an empty or overly long device name is rejected with a clear message.
- Repeated failed redemption attempts from one source are rate limited.
- A device that already holds a valid token and redeems another invitation receives a separate new device registration and token.
- A lost token cannot be recovered; the guest needs a new invitation.
- Invitation tokens and access tokens never appear in logs or admin lists in full.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST let a guest redeem an invitation token together with a device name to register a device.
- **FR-002**: System MUST accept redemption only when the invitation is active, within its start and end dates, and below its usage limit.
- **FR-003**: System MUST issue a unique, unguessable access token (at least 32 bytes from a cryptographically secure random source) per registered device.
- **FR-004**: System MUST increment invitation usage atomically with device registration so the usage limit can never be exceeded.
- **FR-005**: System MUST store only a non-reversible representation of access tokens, and show the token to the guest only once at issuance.
- **FR-006**: System MUST associate each access token with exactly one device and one invitation, and grant only the invitation's privileges.
- **FR-007**: System MUST refuse player use for missing, malformed, unknown, or revoked tokens.
- **FR-008**: System MUST refuse tokens whose device is deactivated, whose invitation is deactivated, or whose invitation has passed its end date.
- **FR-009**: System MUST give failed redemptions a generic message that does not reveal why the invitation was rejected.
- **FR-010**: System MUST limit repeated failed redemption attempts from the same source.
- **FR-011**: System MUST validate the device name (required, trimmed, 1–64 characters).
- **FR-012**: The administrator device list MUST show the registered device with its name and a non-sensitive key, linked to its invitation.

### Key Entities

- **Invitation**: Existing shareable token with validity dates, usage limit, usage count, privileges, and active state.
- **Device**: A guest's registered device with a name, a non-sensitive key, a link to its invitation, and an active state.
- **Access Token**: Secret credential held by one device; identifies the device and its privileges; revoked when the device or invitation is deactivated or expires.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A guest with a valid invitation can go from opening the invitation to using the player in under 30 seconds.
- **SC-002**: 100% of requests with missing, invalid, or revoked tokens are refused.
- **SC-003**: Under concurrent redemption, an invitation is never used more times than its usage limit (0 over-limit registrations in testing).
- **SC-004**: After an administrator deactivates a device or invitation, 100% of that device's following requests are refused within 5 seconds.
- **SC-005**: 100% of permitted/not-permitted actions match the invitation's privileges in acceptance testing.

## Assumptions

- Builds on the existing invitation generation and administrator management (spec 002 and 003); invitation tokens, privileges, and device/invitation lists already exist.
- Access tokens remain valid until revoked or until the invitation end date, whichever comes first.
- Guests need no account or password; possession of the access token is the credential.
- Administrator authentication is handled by the existing host environment and is out of scope.
- Token refresh or renewal is out of scope; a guest needing renewed access uses a new invitation.
