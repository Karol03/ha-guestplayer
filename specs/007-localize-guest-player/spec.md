# Feature Specification: Polish and English Guest Player

**Feature Branch**: `master` (no feature branch created)

**Created**: 2026-12-17

**Status**: Draft

**Input**: User description: "Make player translation to polish. Support polish and english."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Open the player in my language (Priority: P1)

As a guest, I want the player to open in Polish or English based on my browser preferences, so I can use it without changing settings first.

**Why this priority**: Most guests should get a language they understand as soon as they open an invitation.

**Independent Test**: Open the player in fresh browser profiles with Polish, English, and unsupported language preferences. Check the first player message and the available controls.

**Acceptance Scenarios**:

1. **Given** no saved player choice and the browser lists an unsupported language followed by Polish (including Polish for Poland) and then English, **When** a guest opens the player, **Then** the first player message and subsequent interface appear in Polish.
2. **Given** no saved choice and English is the highest-ranked supported browser language, **When** a guest opens the player, **Then** the player appears in English.
3. **Given** no saved choice and the browser lists no supported language or provides no preference, **When** the guest opens the player, **Then** the interface appears in English.

---

### User Story 2 - Switch between Polish and English (Priority: P2)

As a guest, I want to choose the other language without leaving the player, so I can use whichever language I prefer on this browser.

**Why this priority**: A browser's language may not match the preference of the person using it.

**Independent Test**: Switch from English to Polish with an active session and a populated queue, reload, then switch back to English.

**Acceptance Scenarios**:

1. **Given** an English player with active playback and visible queue entries, **When** the guest selects Polish, **Then** player labels and messages switch to Polish without interrupting playback, clearing the queue, or requiring a new invitation.
2. **Given** a guest explicitly chose Polish from an English-preference browser, **When** they reload the player on the same origin in the same browser profile, **Then** it still appears in Polish. Selecting English again overrides that choice.
3. **Given** the player has loaded but the active invitation is missing or has ended, **When** the guest selects the other language, **Then** the player explains the access issue in that language without showing controls the guest cannot use.

---

### User Story 3 - Understand errors and accessibility labels (Priority: P3)

As a guest, I want help and feedback in my chosen language, including what assistive technology announces, so I can operate the player and recover from common problems.

**Why this priority**: Translated buttons alone are not enough when a guest encounters an error or relies on a screen reader.

**Independent Test**: In each language, inspect control and status announcements and exercise empty search, an unavailable playback action, and a lost connection.

**Acceptance Scenarios**:

1. **Given** either language is active, **When** the guest searches, sees an empty result or queue, or encounters an offline or failed-action state, **Then** the player's labels, hints, statuses, and errors use that language rather than messages from the music service.
2. **Given** a guest switches languages using the keyboard, **When** they navigate the playback, search, or queue controls with assistive technology, **Then** the language selector remains operable and the player exposes the new language and localized accessible labels.
3. **Given** media results and queue entries contain titles and artist names in different languages, **When** the guest switches the interface language, **Then** media metadata and the guest's search text remain unchanged, while player-supplied placeholders such as an unknown-title label are translated.
4. **Given** a search term and media metadata with Polish diacritics, **When** the guest searches or receives a live player update, **Then** the service receives the original input and the guest sees the original returned text without missing or replaced characters.

### Edge Cases

- An unrecognized saved language is ignored. If the browser cannot remember a choice, guests can still switch for the current page; a reload uses the browser preference or English fallback.
- During loading, reconnection, and other player states in which playback controls are disabled or hidden, visible feedback still uses the active language.
- If an error has no specific guest-facing wording, show a generic message in the active language rather than raw service text.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The guest player MUST support Polish and English from its first rendered message. Language selection MUST use, in order, a valid saved choice, the first supported language in the browser's preference order (including regional variants of Polish and English), or English if neither applies.
- **FR-002**: The guest player MUST offer a keyboard-accessible language selector with both choices named in their own language: `Polski` and `English`. It MUST remain available while the player is open, including its access-ended screen.
- **FR-003**: Choosing a language MUST update the player in place and preserve playback, queue contents, current search text, session, and permissions. The player MUST remember an explicit choice across reloads and visits on the same origin in the same browser profile when the browser permits it.
- **FR-004**: The active language MUST be used for all player-owned text: controls and headings; playback, search, and queue hints; placeholders; loading, empty, offline, unavailable, access-ended, and action-error messages; and accessible names and announcements. The player MUST identify the active language to assistive technology. Unmapped service errors MUST use a generic localized message.
- **FR-005**: Guest-entered text, media titles, artist and album names, and other supplied media metadata MUST not be translated by the player. Player-generated text for missing metadata MUST use the active language.
- **FR-006**: Player assets and text exchanged in both directions between the browser, GuestPlayer, and Music Assistant MUST use UTF-8. Polish characters MUST survive requests, responses, and live messages without corruption.

### Key Entities *(include if feature involves data)*

- **Player language preference**: A guest's optional explicit choice of Polish or English for this player in this browser profile.
- **Player-owned text**: Interface wording and feedback supplied by the player, separate from media metadata and guest-entered text.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every player-owned string and accessible label exercised in the playback, search, queue, and error-state acceptance scenarios appears in the active language. No raw service error text appears in those scenarios.
- **SC-002**: In all first-visit and reload scenarios, the first player message uses the language selected by the documented priority order, including regional variants and unsupported preferences.
- **SC-003**: Switching language updates visible text and accessible labels within one second, without a page reload or interruption to active playback.
- **SC-004**: In a first-use check, at least 9 of 10 guests can find the language selector and switch to their intended language within 30 seconds without assistance.
- **SC-005**: All Polish diacritics in the round-trip validation sample are preserved exactly after decoding in both directions, including in search input, returned metadata, and live updates.

## Assumptions

- Scope is the guest player interface. The separate invitation redemption page, host administration, Home Assistant add-on settings, and documentation are not in scope.
- There is no shared or account-level language preference. Guests using different browsers may choose independently.
- Translation does not change search matching, permission rules, playback behavior, or the available set of player features.
