# Feature Specification: Guestplayer Search Result Images

**Feature Branch**: `master` (no feature branch created)

**Created**: 2026-12-18

**Status**: Draft

**Input**: User description: "Implement images for searching results"

**Planning clarification**: Use small thumbnails on the left of search result rows only, with a vinyl-record placeholder styled to match the player theme. Do not display artwork or placeholders in the queue or Now Playing.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Recognize search results by artwork (Priority: P1)

As a guest, I want to see artwork next to songs, artists, and playlists in search results so I can recognize the item I want, especially when names are similar.

**Why this priority**: Artwork helps guests distinguish matches without changing how they search or select a result.

**Independent Test**: Search for matches with distinct artwork in all three categories, including two results with the same title, and browse the results on phone and desktop layouts.

**Acceptance Scenarios**:

1. **Given** a search returns songs, artists, and playlists with available artwork, **When** the guest visits each category, **Then** each result shows its own small thumbnail to the left of the existing title and any secondary text.
2. **Given** two results share a title and have different artwork, **When** the guest views them, **Then** each shows its corresponding artwork. Switching categories or replacing the query never leaves artwork from an earlier result beside a different item.
3. **Given** results are viewed by keyboard, touch, or with a screen reader, **When** the guest browses them, **Then** thumbnails add no focus stops or duplicate announcements, and existing text and actions remain available.

### User Story 2 - Use search when artwork is unavailable (Priority: P2)

As a guest, I want to keep browsing and queueing results even if an image is missing or slow to appear.

**Why this priority**: Artwork is supplemental and must not interrupt search or queueing.

**Independent Test**: Search for results with missing, delayed, failed, and non-shareable artwork, using invitations with and without queue-add permission.

**Acceptance Scenarios**:

1. **Given** a result has no image or its image cannot be displayed, **When** the guest views it, **Then** a vinyl-record placeholder that matches the player theme occupies the left thumbnail space without a broken-image indicator or search error.
2. **Given** an image is still loading, **When** the result appears, **Then** the guest can read the title and use any permitted action immediately; the row does not shift when the thumbnail appears.
3. **Given** a result includes private artwork that cannot be shared with guests, **When** the result is shown, **Then** a placeholder is displayed and no private source address, path, or credential is exposed to the guest.
4. **Given** a guest browses search results, **When** they view rows with or without art, **Then** eligible songs and playlists retain their existing add-to-queue behavior, artists remain browse-only, and guests without queue-add permission see no queue-add controls. Guests without search permission still cannot access search.
5. **Given** a song has search artwork, **When** that song appears in the queue or plays, **Then** neither the queue nor Now Playing displays artwork or a vinyl-record placeholder.

### Edge Cases

- An empty category, a search with no matches, and a failed search retain their existing distinct feedback and show no thumbnail placeholders.
- Clearing or replacing a search removes its rows; late artwork from an old result never appears in a new row.
- A thumbnail or placeholder does not obscure titles or make queue controls unreachable on narrow screens.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Guestplayer MUST display a small thumbnail on the left of each search result with available, guest-shareable artwork in Songs, Artists, and Playlists, associating artwork with the specific result rather than its display name.
- **FR-002**: Guestplayer MUST display a vinyl-record placeholder styled to match the player theme in the same space while artwork is pending or when it is missing, unshareable, or fails to display. Artwork MUST NOT delay result text or permitted actions, produce a search error, or shift the row when it appears.
- **FR-003**: Guestplayer MUST preserve existing result text, category and search feedback, search and queue permissions, and queue behavior. Artist results MUST remain browse-only.
- **FR-004**: Thumbnails and placeholders MUST be decorative to assistive technology, introduce no interactive controls or focus stops, and leave result text and existing controls usable on phone and desktop layouts.
- **FR-005**: Guestplayer MUST NOT expose private artwork source addresses, paths, or credentials to guests.
- **FR-006**: Guestplayer MUST show artwork only for results in the current query and visible category, without carrying forward images from replaced or cleared results.
- **FR-007**: Guestplayer MUST NOT display artwork or artwork placeholders in the queue or Now Playing.

### Key Entities *(include if feature involves data)*

- **Search result**: A song, artist, or playlist match with an existing title, optional secondary text, and existing action eligibility.
- **Result artwork**: An optional image associated with a specific result and shown only when available to the guest; otherwise the result shows the themed vinyl-record placeholder.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In a mixed-result search covering all three categories and duplicate titles, 100% of rows with displayable artwork show the correct thumbnail, with zero mismatched thumbnails after switching categories or replacing the query.
- **SC-002**: In checks with missing, blocked, failed, and intentionally delayed images, 100% of affected rows show the themed vinyl-record placeholder until artwork can be displayed, and their text and eligible actions remain available while images load.
- **SC-003**: In a first-use check with visually distinct matches that share a title, at least 9 of 10 guests identify the result matching a reference image within 15 seconds of the category results appearing, without assistance.
- **SC-004**: Across phone and desktop checks, search thumbnails and placeholders appear to the left of result text, with zero thumbnails or placeholders in the queue and Now Playing.

## Assumptions

- The existing music catalog supplies artwork where available. Finding replacement artwork from other catalogs or letting guests upload images is out of scope.
- This change applies only to Guestplayer search result rows, not queue rows, now-playing views, or standalone album results.
