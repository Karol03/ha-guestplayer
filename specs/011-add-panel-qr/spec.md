# Feature Specification: Quick Invitation QR Codes for Home Assistant Panels

**Feature Branch**: `master` (no feature branch created)

**Created**: 2026-12-18

**Status**: Draft

**Input**: User description: "Add fast QR code generation to use in other homeassistant panels"

**Scope update (2026-12-18)**: Administrators can enable fast invitations and set their lifetime, usage limit, and permissions. When enabled, a Home Assistant dashboard can trigger creation and receive a fresh, ready-to-share invitation with those settings.

**Dashboard setup update**: The **Dashboard invitation** switch next to **Guest player** enables or disables generation using the saved preset. The icon or name opens the properties dialog, where lifetime, usage limit, and privileges can be saved independently of enablement. Trying to enable generation without saved properties opens the dialog and leaves generation off. The dashboard can embed GuestPlayer's built-in invitation page or open it on demand, without a GuestPlayer resource installation.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Configure and trigger a fast invitation (Priority: P1)

A GuestPlayer administrator saves the preset once. From a configured Home Assistant dashboard, an authorized administrator then generates a fresh invitation and sees its link and QR code without opening the GuestPlayer admin panel or filling in a form again.

**Why this priority**: The dashboard shortcut removes the repeated setup from sharing a guest invitation.

**Independent Test**: Save and enable a preset, trigger generation from a dashboard, and compare the result with the preset and the resulting invitation in GuestPlayer.

**Acceptance Scenarios**:

1. **Given** a fresh or upgraded installation, **When** an administrator checks fast invitations, **Then** they are disabled until the administrator configures and enables them.
2. **Given** an administrator enters valid settings, **When** they save and enable the preset, **Then** the settings persist after a restart; an invalid or incomplete enabled preset cannot replace a valid one.
3. **Given** a valid enabled preset and an authorized administrator on a configured dashboard, **When** they trigger generation, **Then** GuestPlayer creates a fresh invitation valid immediately for the configured lifetime, with the configured usage limit and permissions, and returns its guest-facing link for display as a QR code.
4. **Given** a previously created invitation, **When** an administrator updates or disables the preset, **Then** existing invitations are unchanged. A later successful generation uses the updated settings, and triggering while disabled returns a clear error without creating anything.
5. **Given** a signed-out, non-admin, or otherwise unauthorized viewer, **When** they attempt to trigger generation, **Then** no invitation or invitation link is returned and no invitation is created.
6. **Given** a successful dashboard generation followed by a failed request or QR rendering failure, **When** the dashboard reports the failure, **Then** it never presents the previous invitation as the new result and keeps the new link available if creation succeeded.

### User Story 2 - Export a panel-ready invitation QR code (Priority: P2)

A Home Assistant administrator creates a GuestPlayer invitation and takes its QR image to another Home Assistant dashboard or panel. They do not have to re-enter the invitation link or use a separate QR generator.

**Why this priority**: Reusing the existing invitation result saves setup time and avoids mistakes when copying invitation links.

**Independent Test**: Create an invitation, retrieve its QR image from the result, add it to an image-capable Home Assistant dashboard card, and scan it there.

**Acceptance Scenarios**:

1. **Given** an administrator has the result of a newly created invitation, **When** they retrieve its QR image, **Then** they get a standalone image without leaving the result or re-entering the link.
2. **Given** the image is displayed in another Home Assistant panel, **When** a guest scans it with a phone, **Then** the scan yields the exact full guest-facing invitation URL shown in the creation result and opens GuestPlayer without manual token entry.
3. **Given** an administrator creates a second invitation with a different link, **When** they retrieve its QR image, **Then** it encodes the second invitation's link, and the previously retrieved image still encodes the first link.
4. **Given** Home Assistant and GuestPlayer are reachable but internet access is unavailable, **When** an administrator creates an invitation and retrieves the QR image, **Then** the image is available and encodes the same link as the result.
5. **Given** an administrator has the QR image and an image-capable dashboard card, **When** they follow the setup guidance, **Then** they can place the image without cropping and confirm it is scannable.

### User Story 3 - Recover safely when an invitation or its QR image is unusable (Priority: P3)

An administrator can still share the invitation link if the QR image is unavailable. A QR image already placed in a panel does not keep an expired or revoked invitation usable.

**Why this priority**: A display failure should not block sharing, and a copied image must not change who can join.

**Independent Test**: Make QR generation fail for a successfully created invitation and copy the link; separately, scan a previously placed QR image after its invitation expires or is revoked.

**Acceptance Scenarios**:

1. **Given** invitation creation succeeds but QR generation fails, **When** the administrator views the result, **Then** it says the QR image is unavailable, the invitation link remains copyable, and no image from a previous invitation is offered.
2. **Given** a previously placed QR image points to an expired or revoked invitation, **When** a guest scans and opens it, **Then** the existing invitation rejection behavior applies and no guest access is granted.
3. **Given** a person can view the target dashboard but is not a Home Assistant administrator, **When** they try to generate a new GuestPlayer invitation QR code, **Then** they cannot create an invitation or retrieve an image from the administrator's creation result.
4. **Given** an administrator is preparing to reuse an invitation image, **When** they view the sharing option, **Then** they are told that anyone who sees it can use the invitation while its existing rules allow, and that they should place it only where intended viewers can see it.

### Edge Cases

- The guest-facing address differs from the Home Assistant address: the image encodes the guest-facing invitation link, not the dashboard address.
- The destination panel reduces the display size: the setup guidance states how to display the image without cropping it and to check scannability before sharing.
- Internet access is unavailable, but the administrator can still reach Home Assistant and create invitations: QR generation and retrieval remain available without contacting an external QR service.
- The guest-facing address is missing or invalid: fast generation reports the configuration error without creating an invitation.
- Loading the default dashboard view or reloading an invitation result does not mint an invitation. The dedicated Ingress popup creates one invitation when explicitly opened and displays its QR and copyable URL. A manually placed dashboard button and external popup components are supported.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: GuestPlayer MUST let a Home Assistant administrator retrieve a standalone QR image directly from a successful invitation creation result, without re-entering the link.
- **FR-002**: The image MUST encode the exact full guest-facing URL for that result and MUST remain scannable when displayed without cropping in an image-capable Home Assistant dashboard card or panel. Previously retrieved images MUST remain tied to their original links.
- **FR-003**: QR image generation and retrieval MUST work while Home Assistant and GuestPlayer are reachable but internet access is unavailable. GuestPlayer MUST NOT send the invitation URL to an external QR generation service.
- **FR-004**: If the QR image cannot be generated, the result MUST indicate that the image is unavailable, keep the current invitation link copyable, and never offer a stale image.
- **FR-005**: The feature MUST preserve existing administrator permissions, invitation creation rules, and guest access checks, including expiration and revocation. Viewing a panel MUST NOT grant permission to create invitations.
- **FR-006**: GuestPlayer MUST tell administrators that the image contains an invitation usable by anyone who can see it, subject to existing invitation rules. The setup guidance MUST explain how to place and scan-check it in an image-capable Home Assistant dashboard without cropping it.
- **FR-007**: GuestPlayer MUST let an administrator save one persistent fast-invitation preset with an enable switch, lifetime, usage limit, and permissions. Fast invitations MUST default to disabled. Invalid settings MUST NOT replace a valid preset.
- **FR-008**: A configured Home Assistant dashboard MUST let an authorized administrator explicitly trigger one new invitation per successful request and receive its full guest-facing link for QR display without installing a GuestPlayer dashboard resource. The default embedded view and result reload MUST NOT create an invitation, and generation MUST NOT accept per-request overrides. Guest access MUST start at generation and last for the saved lifetime, subject to normal access rules.
- **FR-009**: Disabled fast invitations, missing or invalid guest-facing address, and unauthorized requests MUST fail without creating an invitation. Updating or disabling the preset MUST affect only future generation. The existing manual creation flow MUST remain available.
- **FR-010**: A failed trigger MUST NOT display a stale result as current. If creation succeeds but the dashboard cannot render the QR image, it MUST keep the fresh link copyable and report the rendering failure.

### Key Entities

- **Guest invitation**: An existing access grant with a full guest-facing link and its existing access rules.
- **Invitation QR image**: A reusable, static representation of one invitation link; it does not grant access beyond the invitation itself.
- **Destination panel**: An image-capable Home Assistant dashboard or panel with its own audience.
- **Fast invitation preset**: One installation-wide set of administrator-controlled defaults for immediate invitation creation; it does not itself grant guest access.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In at least 19 of 20 consecutive successful invitation creations on a reachable Home Assistant installation, the panel-ready QR image is available within one second of the invitation result appearing.
- **SC-002**: All 10 sample images displayed in a Home Assistant dashboard card using the setup guidance scan to the exact invitation URL on each of two standard phone camera apps.
- **SC-003**: At least 4 of 5 Home Assistant administrators can retrieve an image and display it in a second dashboard on their first attempt, within two minutes using the setup guidance and without re-entering the URL.
- **SC-004**: No guest access is granted in any verification scan of images for expired or revoked invitations.
- **SC-005**: On a reachable Home Assistant installation with an authorized dashboard already open, at least 19 of 20 consecutive fast-generation clicks show a fresh scannable QR code within one second, without a visit to the GuestPlayer panel between clicks.

## Assumptions

- The QR payload is a GuestPlayer invitation link, not arbitrary text or unrelated URLs.
- The dashboard trigger is for administrators already authorized to create GuestPlayer invitations. The separate static image export can be placed in any image-capable panel by its administrator. Automatic rotation, standing invitation links, and delegated generation for non-administrators are out of scope.
- The administrator chooses and controls the destination panel's audience. GuestPlayer does not manage permissions for the destination panel.
