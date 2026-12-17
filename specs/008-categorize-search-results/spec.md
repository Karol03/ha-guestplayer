# Feature Specification: Categorized Guestplayer Search Results

**Feature Branch**: `master` (no feature branch created)

**Created**: 2026-12-17

**Status**: Draft

**Input**: User description: "Split Guestplayer search results into `Songs | Artists | Playlists` categories."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Find results by type (Priority: P1)

As a guest, I want to switch between songs, artists, and playlists for one search so I can find the kind of result I want without scanning a mixed list.

**Why this priority**: Separating results by type is the primary change and makes both artist and playlist matches easier to find.

**Independent Test**: Search for a term with songs, artists, playlists, and standalone albums among its matches, then switch through the three categories using only the keyboard.

**Acceptance Scenarios**:

1. **Given** a fresh Guestplayer view and a query with matches of all three supported types, **When** the first search completes, **Then** the category controls are shown in the order Songs, Artists, Playlists, with Songs selected and only song matches visible.
2. **Given** a completed search with results of all three types, **When** the guest selects Artists, then Playlists, then Songs, **Then** each selection shows only the matching type for the same query without requiring another search, and the selected category is apparent visually and to assistive technology.
3. **Given** a query with matching album records as well as matches of supported types, **When** the guest inspects all three categories, **Then** no standalone album record is shown; a matching song can still appear under Songs even if it belongs to an album.

### User Story 2 - Understand missing or unavailable results (Priority: P2)

As a guest, I want to tell whether my chosen category is empty or the search did not return results, so I know whether to switch categories, change the query, or retry.

**Why this priority**: An empty category should not make matches in other categories appear unavailable.

**Independent Test**: Search for an artist-only match, submit a query with no supported matches, and then exercise an unsuccessful search.

**Acceptance Scenarios**:

1. **Given** the selected Songs category has no matches but Artists does, **When** the search completes, **Then** Guestplayer identifies Songs as empty and all three categories remain selectable; choosing Artists reveals its matches.
2. **Given** Playlists is selected, **When** the guest submits a different query, **Then** earlier matches are cleared, loading feedback is shown while the new search runs, and the completed search shows only the new query's playlist matches or the appropriate empty state.
3. **Given** a query returns no songs, artists, or playlists, **When** the search completes, **Then** Guestplayer shows a search-wide no-results message, not a search error or a category-specific message.
4. **Given** a search cannot complete, **When** the failure is reported, **Then** Guestplayer shows its search-error feedback rather than a no-results message or results from a previous query.

### User Story 3 - Keep using familiar queue actions (Priority: P3)

As a guest, I want to keep adding songs and playlists from search when my invitation allows it, without gaining actions my invitation does not permit.

**Why this priority**: Separating results should not disrupt the guest's existing queue workflow or change their access.

**Independent Test**: Search with invitations that allow and deny queue additions, with a matching song, playlist, and artist available.

**Acceptance Scenarios**:

1. **Given** a guest has search and queue-add permission and the player is available, **When** they add a song from Songs or a playlist from Playlists, **Then** the existing add-to-end behavior applies to the selected item.
2. **Given** a guest can search but cannot add to the queue, **When** they switch categories, **Then** they can browse results without queue-add controls. A guest without search permission does not see the search interface.
3. **Given** a guest with queue-add permission views Artists, **When** they inspect the matches, **Then** artist names are listed without any new queue or playback action.

### Edge Cases

- Identically named matches of different types appear in their respective categories; a shared title does not determine the category.
- A query with only standalone album matches is treated as having no supported matches.
- When the guest clears the query or replaces it before a search completes, old results do not appear for the cleared or replacement query.
- When switching between Polish and English, category labels and feedback follow the active language, without changing the query, selected category, or returned media names.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Guestplayer MUST present exactly three categories for a completed search, in this English label order: Songs, Artists, Playlists. Each category MUST show only matches of its type; standalone album results MUST NOT be displayed.
- **FR-002**: Guestplayer MUST select Songs by default when a guest opens a fresh player view. Guests MUST be able to select any category using keyboard or touch, and the current selection MUST be distinguishable visually and exposed to assistive technology.
- **FR-003**: Switching categories MUST reuse the current search results without changing the query or requiring the guest to search again. Submitting a new query MUST retain the selected category in the current player view and replace prior matches with matches for the new query only.
- **FR-004**: Guestplayer MUST keep all categories available when a completed search has matches in any category. If the selected category is empty, it MUST identify that category as empty. If none have matches, it MUST show a search-wide no-results message. Existing loading and search-error feedback MUST remain distinct from both empty states.
- **FR-005**: Guestplayer MUST preserve existing search permissions, the availability and behavior of song and playlist queue-add actions, and the conditions that disable those actions. Artist matches MUST be browse-only.
- **FR-006**: Category labels, accessible names, and player-provided search feedback MUST use the active English or Polish language. Changing language MUST preserve the query, selected category, and returned media text.
- **FR-007**: Clearing or replacing a query MUST remove results for the previous query, including results that arrive after it was cleared or replaced.

### Key Entities *(include if feature involves data)*

- **Search query**: The guest's search text, shared by all three categories.
- **Search match**: A returned song, artist, or playlist, displayed using its supplied media information.
- **Search category**: A result type that a guest can select to view matching items for the same query.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Across representative mixed, single-type, and album-only searches, 100% of returned song, artist, and playlist matches appear only in their corresponding category, and zero standalone albums are displayed.
- **SC-002**: Once a search completes, a guest can go directly from any category to either of the other two in one selection, without changing or resubmitting the search.
- **SC-003**: In a first-use check with a mixed-result search, at least 9 of 10 guests can locate a named artist and a named playlist within 30 seconds of results appearing, without assistance.
- **SC-004**: In English and Polish, all acceptance checks for empty categories, searches with no supported matches, and search failures show the expected distinct feedback in the active language.

## Assumptions

- Scope is the Guestplayer search view. No new artist detail page, artist playback, album category, or changes to playback or the queue outside search are included.
- Search uses the existing music catalog and matching behavior. Completeness depends on the songs, artists, and playlists available from that catalog; items need not have matches in every category.
- Category selection lasts for the current player view only; it is not saved as a preference.
