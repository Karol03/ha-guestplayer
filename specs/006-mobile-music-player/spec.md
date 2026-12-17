# Feature Specification: Mobile Music Player App

**Feature Branch**: `006-mobile-music-player`

**Created**: 2026-12-17

**Status**: Draft

**Input**: User description: "Create player app. Simple music player that perfectly match mobile screens."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See and control what is playing (Priority: P1)

As a guest on my phone, I want a single "now playing" screen showing the current track and simple controls so that I can play, pause, skip, and adjust volume with one thumb.

**Why this priority**: Viewing and controlling playback is the core value of a music player.

**Independent Test**: Open the app on a phone with music playing; confirm the track details are visible and each control works without scrolling or zooming.

**Acceptance Scenarios**:

1. **Given** a track is playing, **When** the guest opens the app, **Then** they see cover art, title, artist, elapsed and total time, and a progress bar.
2. **Given** the now playing screen, **When** the guest taps play/pause, next, or previous, **Then** playback changes accordingly and the display updates immediately.
3. **Given** the now playing screen, **When** the guest drags the progress bar, **Then** playback jumps to that position.
4. **Given** the now playing screen, **When** the guest changes volume, **Then** the volume changes and the level is shown.
5. **Given** nothing is playing, **When** the guest opens the app, **Then** an empty state explains that nothing is playing and how to start music.

---

### User Story 2 - Fit every phone screen perfectly (Priority: P1)

As a guest, I want the app to fill my phone screen exactly, in portrait or landscape, so that it feels like a native app.

**Why this priority**: Perfect mobile fit is the explicit requirement of this feature.

**Independent Test**: Open the app on a range of phone sizes and orientations; confirm no horizontal scrolling, clipped content, or overlap, and that notches and system bars do not cover controls.

**Acceptance Scenarios**:

1. **Given** any phone screen from small (320 px wide) to large, **When** the app loads, **Then** all content fits the width and the main screen fits the height without page scrolling.
2. **Given** a device with a notch, rounded corners, or home indicator, **When** the app is shown, **Then** no control or text is hidden behind them.
3. **Given** the guest rotates the device, **When** orientation changes, **Then** the layout adapts without losing playback state or position.
4. **Given** any interactive control, **When** the guest taps it, **Then** its touch target is comfortably large (at least 44 px) and text stays readable without zooming.
5. **Given** the on-screen browser bar shows or hides, **When** the guest scrolls or interacts, **Then** the layout stays correctly sized with no gaps.

---

### User Story 3 - Browse the queue and choose a track (Priority: P2)

As a guest, I want to see upcoming tracks and pick one so that I can choose what plays next.

**Why this priority**: Adds choice beyond skip controls, but playback works without it.

**Independent Test**: Open the queue, tap a track, and confirm it starts playing.

**Acceptance Scenarios**:

1. **Given** a queue exists, **When** the guest opens the queue view, **Then** they see the current and upcoming tracks with title, artist, and cover art.
2. **Given** the queue view, **When** the guest taps a track, **Then** it starts playing and the now playing screen reflects it.
3. **Given** a long queue, **When** the guest scrolls, **Then** only the list scrolls while controls stay reachable.

---

### User Story 4 - Stay in sync and handle problems (Priority: P2)

As a guest, I want the display to reflect the real playback state and to tell me clearly when something is wrong.

**Why this priority**: Trust in the controls depends on accurate state and clear feedback.

**Independent Test**: Change playback from another source and confirm the app updates; disconnect the network and confirm a clear message appears and recovery is automatic.

**Acceptance Scenarios**:

1. **Given** the app is open, **When** playback changes from another source, **Then** the display updates within a few seconds without a manual refresh.
2. **Given** the connection is lost, **When** the guest views the app, **Then** a clear offline message is shown and controls are disabled.
3. **Given** the connection returns, **When** the app reconnects, **Then** it shows current state automatically and re-enables controls.
4. **Given** a command fails, **When** the guest taps a control, **Then** a short friendly error is shown and the display stays accurate.

---

### Edge Cases

- Very long track, artist, or album names: truncated gracefully without breaking layout.
- Missing cover art: a placeholder image is shown.
- Very small screens (320 px wide) and very tall/narrow screens (foldables, 21:9 devices).
- Split-screen or reduced-height windows: controls remain usable.
- Dark and light system appearance: text and controls keep readable contrast.
- Rapid repeated taps on next/previous: no flicker or wrong state.
- Guest without a valid session: the app does not show player controls and explains access is needed.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The app MUST show the current track's cover art, title, artist, elapsed time, total time, and progress.
- **FR-002**: Users MUST be able to play, pause, skip to next, and return to previous track.
- **FR-003**: Users MUST be able to seek by dragging the progress bar.
- **FR-004**: Users MUST be able to adjust volume and see the current level.
- **FR-005**: The app MUST display an empty state when nothing is playing.
- **FR-006**: The app MUST show the playback queue and let users start any listed track.
- **FR-007**: The layout MUST fit all phone screen widths from 320 px upward in portrait and landscape without horizontal scrolling or clipped content.
- **FR-008**: The layout MUST respect device safe areas (notches, rounded corners, system bars) and the changing visible browser area.
- **FR-009**: All interactive controls MUST have touch targets of at least 44 px and be operable with one hand.
- **FR-010**: Text MUST stay readable without zooming, and long text MUST be truncated without breaking the layout.
- **FR-011**: The app MUST show a placeholder when cover art is unavailable.
- **FR-012**: The app MUST reflect playback changes made elsewhere without manual refresh.
- **FR-013**: The app MUST show a clear offline state, disable controls while disconnected, and reconnect automatically.
- **FR-014**: The app MUST show brief, friendly error messages when a command fails.
- **FR-015**: The app MUST only offer controls to guests with a valid session, using the existing guest access mechanism.
- **FR-016**: The app MUST follow the device's light or dark appearance with sufficient contrast.

### Key Entities

- **Track**: A playable item with title, artist, album, cover art, and duration.
- **Playback State**: Current track, play/pause status, position, and volume.
- **Queue**: Ordered list of current and upcoming tracks.
- **Guest Session**: The guest's access that permits viewing and controlling playback.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: On 100% of tested phone sizes (320 px width and up) in both orientations, there is no horizontal scrolling, clipped content, or control hidden by device cut-outs.
- **SC-002**: 95% of first-time guests can play, pause, and skip a track within 10 seconds of opening the app, without instructions.
- **SC-003**: Control actions show visible feedback in under 1 second in normal conditions.
- **SC-004**: Changes made from other sources appear in the app within 3 seconds.
- **SC-005**: After a connection loss, the app recovers and shows correct state within 10 seconds of the network returning.
- **SC-006**: The main screen is usable (visible and interactive) within 3 seconds of opening on a typical mobile connection.

## Assumptions

- The app is for guests using their own phone browser, accessed through the existing invitation/guest access flow.
- Playback is performed by the household's existing music system via the existing backend; the app does not play audio on the phone itself.
- Library search and playlist management are out of scope for this version; the queue is the only browsing surface.
- A single target player is controlled; player selection is out of scope.
- Supported devices are current mainstream phones; tablets and desktops only need to remain usable, not optimized.
- Interface text is in English for this version.
