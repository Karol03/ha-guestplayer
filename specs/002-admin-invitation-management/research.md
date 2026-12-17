# Research: Admin Invitation Management

## Decision: Reuse the existing Home Assistant ingress and admin authorization boundary

**Rationale**: The backend already requires verified Home Assistant identity/source headers and configured administrator IDs for `/api/v1/admin/*`, and the asset middleware blocks `/admin` when the request is not from supervisor ingress. The new feature should extend that boundary rather than create a second authentication mechanism.

**Alternatives considered**: Public admin routes with application-level login; rejected because the user explicitly requires access only from the authenticated Home Assistant panel and never directly from the internet.

## Decision: Add a numbered SQLite migration for invitation and device records

**Rationale**: The repository uses numbered migration modules and a schema-version table. A new migration preserves fresh-database and restart behavior while allowing existing add-on databases to be upgraded without destructive replacement.

**Alternatives considered**: Extending the initial schema or creating tables at request time; rejected because both would weaken upgrade safety and migration lifecycle coverage.

## Decision: Generate tokens on the backend with 64 random bytes and base64 encode them

**Rationale**: Token generation must not depend on browser randomness or predictable identifiers. The backend is the trust boundary that persists the invitation and can use the platform cryptographic random source, then return the exact encoded token once after creation.

**Alternatives considered**: Client-generated tokens; rejected because the client is not the authority for persisted authorization values. UUIDs; rejected because they do not satisfy the specified 64-byte entropy requirement.

## Decision: Validate invitation constraints in the backend and mirror them in the form

**Rationale**: Backend validation protects the contract regardless of caller; frontend validation gives immediate feedback. Date comparisons use the existing UTC-aware time convention, with the end date constrained both relative to the current time and after the submitted start date.

**Alternatives considered**: Frontend-only validation; rejected because API callers and stale forms could bypass it.

## Decision: Render the QR code in the admin frontend from the returned token

**Rationale**: The API contract only needs to return the exact token string, while the UI can render it as a scannable QR code and text. A maintained QR encoder dependency is preferable to handwritten encoding logic and keeps the backend response technology-neutral.

**Alternatives considered**: Returning a server-generated image; rejected because it adds binary response/storage complexity without changing the user outcome.

## Decision: Preserve inactive records and derive effective invitation status

**Rationale**: The specification requires historical visibility of devices and invitations. Manual deactivation is stored explicitly; expiration and usage exhaustion make an invitation effectively inactive for display and authorization without deleting its record.

**Alternatives considered**: Hard deletion; rejected because it loses administrative history and usage information.
