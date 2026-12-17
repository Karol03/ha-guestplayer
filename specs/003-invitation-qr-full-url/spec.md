# Feature Specification: Invitation QR Code Encodes Full URL

**Feature Branch**: `003-invitation-qr-full-url`

**Created**: 2026-12-16

**Status**: Draft

**Input**: User description: "Change the admin QR code to full url."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Scan invitation QR to open the guest page (Priority: P1)

After an admin generates an invitation, the QR code shown in the admin interface currently contains only the raw invitation token. The admin wants the QR code to contain the complete, ready-to-open invitation URL, so a guest can scan it with a phone camera and land directly on the guest page with the invitation applied.

**Why this priority**: This is the whole feature; a token-only QR is not usable by a standard camera app.

**Independent Test**: Generate an invitation, scan the displayed QR code with a standard phone camera, and confirm it opens the full invitation URL.

**Acceptance Scenarios**:

1. **Given** an admin has just generated an invitation, **When** the QR code is displayed, **Then** scanning it yields the full invitation URL (complete address including the invitation token).
2. **Given** a guest scans the QR code with a standard camera app, **When** they open the result, **Then** the guest page loads with the invitation recognized, without manually entering a token.
3. **Given** an invitation is displayed, **When** the admin views the result, **Then** the URL encoded in the QR code matches the invitation's full URL and the token remains available to copy.

---

### Edge Cases

- The admin interface is reached through a different address than guests use (for example, a local or internal address): the encoded URL must point to the address guests use, not an unreachable one.
- A new invitation is generated after a previous one: the QR code is replaced and never shows a stale URL.
- The QR code cannot be rendered: the existing error message is still shown and the token stays available.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The invitation QR code MUST encode the full invitation URL, not the bare token.
- **FR-002**: The encoded URL MUST be complete (scheme, host, and path) and include the invitation token so that opening it applies the invitation.
- **FR-003**: The URL MUST point to the address guests use to reach the guest page.
- **FR-004**: The QR code MUST update whenever a new invitation is generated.
- **FR-005**: The invitation token MUST remain displayed and copyable alongside the QR code.
- **FR-006**: The QR image's accessible description MUST reflect that it contains the invitation link.

### Key Entities

- **Invitation**: A guest access grant with a token and an expiry; has a full URL that opens the guest page with the invitation applied.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of generated invitation QR codes, when scanned, yield a complete URL that opens the guest page.
- **SC-002**: A guest can join from the QR code in a single scan with no manual token entry.
- **SC-003**: Scanning a QR code with a standard phone camera app takes the guest to the invitation page in under 10 seconds.

## Assumptions

- The guest page can already accept an invitation token via a URL; if no such URL form exists, defining it is in scope for planning.
- The guest-facing base address is known to the admin interface (for example, via configuration), otherwise the address the admin uses is the fallback.
- Existing invitation generation, expiry, and token display behavior is unchanged.
