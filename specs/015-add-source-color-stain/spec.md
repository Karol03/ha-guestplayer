# Feature Specification: Source-Colored Search Artwork Stains

**Feature Branch**: `master` (no feature branch created)

**Created**: 2026-12-18

**Status**: Draft

**Input**: User description: "In the background of the image in searching results, add the paint stain with the color matching the source of the result."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Recognize a search result's source at a glance (Priority: P1)

As a guest browsing music search results, I want a paint stain behind each eligible thumbnail in the result source's color so I can tell results from different sources apart without opening them.

**Why this priority**: The accent gives guests a quick source cue while leaving the artwork, title, and controls recognizable.

**Independent Test**: Search a catalog with songs, artists, and playlists from at least two sources with defined colors. Compare the thumbnails in each category on phone and desktop layouts, then repeat with an unmapped source and with unavailable artwork.

**Acceptance Scenarios**:

1. **Given** visible results with loaded artwork from two sources with different defined colors, **When** the guest browses Songs, Artists, or Playlists, **Then** each eligible result shows a visible, irregular paint-like stain behind and around its thumbnail in its own source's color, without tinting or covering the image.
2. **Given** results share a source or a title, **When** the guest switches categories or replaces the query, **Then** results from the same source use the same stain color, and no row inherits a stain from a previous result. If the result includes artwork from a different source, the result's source determines the color.
3. **Given** the result's source is missing, unrecognized, or ambiguous, **When** its artwork is shown, **Then** its stain uses the Unknown color.
4. **Given** a result's artwork is pending, missing, or cannot be displayed, **When** its vinyl-record placeholder is visible, **Then** the placeholder retains its existing appearance, text and permitted actions remain immediately usable, and artwork appearing later does not shift the row.
5. **Given** guests with and without queue-add permission browse on a phone or desktop, **When** a stain appears, **Then** it stays in the thumbnail area without hiding text or actions, existing permissions and actions remain unchanged, it adds no focus stops or screen-reader announcements, and it does not appear in the queue or Now Playing.

### Edge Cases

- If a result is associated with multiple catalog sources, use its designated source. If no single source can be determined, use Unknown rather than guessing.
- Empty, failed, and cleared searches show no stains, and late artwork from an earlier query does not add a stain to the current results.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Guestplayer MUST display a visible, irregular paint-like stain behind and around each displayed search thumbnail in Songs, Artists, and Playlists. The stain MUST NOT tint or cover the artwork.
- **FR-002**: The stain MUST use the color associated with the result's source, or its designated primary source if there are several, independent of the artwork origin or result title. The same source MUST use the same color across categories and queries.
- **FR-003**: Guestplayer MUST use the Unknown color for displayed artwork if no single supported source can be determined. The existing vinyl-record placeholder MUST remain unchanged and unstained while artwork is pending or unavailable.
- **FR-004**: A stain MUST belong only to its own result in the current query and visible category. It MUST NOT carry over when results change or appear in empty, failed, or cleared searches, the queue, or Now Playing.
- **FR-005**: The stain MUST remain decorative: it MUST NOT shift the result row, obscure text or controls, change search or queue permissions and actions, or introduce focus stops or screen-reader announcements. No action may depend on distinguishing the stain colors.

| Provider | Stain color |
|---|---|
| Spotify | `#246B42` |
| YouTube | `#921F22` |
| Apple Music | `#B85459` |
| Tidal | `#242424` |
| Local Library | `#435D78` |
| Unknown | `#8C8171` |

### Key Entities *(include if feature involves data)*

- **Search result**: A song, artist, or playlist match with optional thumbnail artwork and a catalog source, which can differ from where the artwork comes from.
- **Source color**: The defined visual color for a recognized catalog source, used consistently wherever a stain is displayed for that source.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Across all three search categories, 100% of sampled rows with loaded artwork and a defined source color show the correct stain, with zero mismatched or stale stains after switching categories or replacing the query.
- **SC-002**: Across phone and desktop checks, 100% of sampled loaded thumbnails with unresolved sources use the Unknown color and 100% of unavailable thumbnails retain the unstained vinyl placeholder, with zero stains in the queue or Now Playing and zero layout shifts when artwork loads.
- **SC-003**: In a first-use check with a reference swatch for a source and mixed-source results with loaded artwork, at least 9 of 10 guests identify a result from that source within 10 seconds of the results appearing, without opening a result.

## Assumptions

- "Source" means the music catalog provider associated with the search result, not the artwork host, search category, or dominant image color.
- The feature builds on the existing search-only thumbnail and vinyl-record placeholder behavior. Local Library refers to local-file catalog media, not streaming media saved to the Music Assistant library.
- The stain supplements existing search cues. New source labels, filters, and changes to queue or playback views are out of scope.
