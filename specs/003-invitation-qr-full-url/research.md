# Research

## Base URL source
- **Decision**: Hardcode `` as a constant in `invitationUrl.ts`.
- **Rationale**: Explicitly specified by the requester; satisfies FR-003 (guest address, not the ingress address).
- **Alternatives**: Env/config option (speculative, violates simplicity); `window.location.origin` (wrong behind HA ingress).

## Token encoding
- **Decision**: Use `encodeURIComponent(token)`.
- **Rationale**: Tokens are base64 (`secrets.token_bytes` → b64), containing `+`, `/`, `=` that corrupt query strings if unescaped. Guest side decodes via standard `URLSearchParams`.
- **Alternatives**: Raw token (ambiguous `+` → space); switching to base64url on backend (changes existing token format).

## Displayed text
- **Decision**: Show the full URL in the `token-text` element below the QR; heading becomes "Invitation link"; alt text "Invitation link QR code".
- **Rationale**: Requirement: text presents the same content as QR (FR-005/FR-006). The raw token is contained in the URL and remains copyable.
