# Feature Specification: Music Assistant Proxy Backend

**Feature Branch**: `005-music-assistant-proxy`

**Created**: 2026-12-16

**Status**: Draft

**Input**: User description: "Implement backend that is a proxy between music assistant and player app. Backend communicates with the music assistant via websockets, and performs actions in the player app."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Control playback from the player app (Priority: P1)

As a guest using the player app, I want my play, pause, skip, seek, and volume actions to take effect on the household's Music Assistant so that I can control the music without access to Music Assistant itself.

**Why this priority**: Playback control through the proxy is the core purpose of the feature.

**Independent Test**: With a connected Music Assistant and a valid guest session, send a playback command from the player app and confirm Music Assistant executes it and the app shows the resulting state.

**Acceptance Scenarios**:

1. **Given** the backend is connected to Music Assistant, **When** a guest sends play, pause, next, previous, seek, or volume change, **Then** the command is applied to the target player and the app shows the updated state.
2. **Given** Music Assistant rejects a command, **When** the guest sends it, **Then** the app receives a clear error and the displayed state is unchanged.
3. **Given** a guest lacks a valid session, **When** they send a command, **Then** it is refused and nothing reaches Music Assistant.

---

### User Story 2 - See live playback state (Priority: P1)

As a guest, I want the player app to show the current track, progress, queue, and volume in real time, including changes made by others or directly in Music Assistant.

**Why this priority**: Without live state, controls feel unreliable and guests cannot see what is playing.

**Independent Test**: Change playback directly in Music Assistant and confirm every connected player app reflects it within seconds, without a manual refresh.

**Acceptance Scenarios**:

1. **Given** a player app is connected, **When** the track, play state, queue, or volume changes in Music Assistant, **Then** the app is updated without user action.
2. **Given** a player app connects or reconnects, **When** it opens, **Then** it receives the current state immediately.
3. **Given** several player apps are connected, **When** one guest changes playback, **Then** all others see the change.

---

### User Story 3 - Browse, search, and queue music (Priority: P2)

As a guest, I want to search the music library and add tracks, albums, or playlists to the queue so that I can contribute to what plays.

**Why this priority**: Adds guest value on top of basic control and state.

**Independent Test**: Search for a known track in the app, add it to the queue, and confirm it appears in the queue in Music Assistant.

**Acceptance Scenarios**:

1. **Given** a connected backend, **When** a guest searches, **Then** matching artists, albums, tracks, and playlists are returned.
2. **Given** search results, **When** a guest adds an item to the queue (next or at the end), **Then** it appears in the queue at the requested position.
3. **Given** a guest removes or reorders a queue item they are permitted to change, **Then** the queue reflects it.

---

### User Story 4 - Stay resilient when Music Assistant is unreachable (Priority: P2)

As an administrator, I want the proxy to recover automatically from Music Assistant outages and report connection health so that guests are not left with a broken player.

**Why this priority**: Network and restart interruptions are routine in a home setup.

**Independent Test**: Stop Music Assistant, observe the app indicate an outage, restart it, and confirm control and live state resume without restarting the backend or app.

**Acceptance Scenarios**:

1. **Given** the connection to Music Assistant drops, **When** the backend detects it, **Then** it retries with increasing delay and player apps are told playback is unavailable.
2. **Given** the connection is restored, **When** the backend reconnects, **Then** it resynchronizes state and notifies player apps.
3. **Given** commands arrive while disconnected, **Then** they fail with a clear "unavailable" error and are not silently queued or dropped.

---

### Edge Cases

- Music Assistant credentials are missing, invalid, or revoked.
- The target player is offline, removed, or renamed in Music Assistant.
- Two guests send conflicting commands at nearly the same time (last accepted command wins; state is broadcast to all).
- A command receives no reply from Music Assistant within the timeout.
- A player app disconnects abruptly or a slow app cannot keep up with updates.
- Music Assistant sends events for players the guest is not allowed to see.
- Malformed or oversized messages from a player app.
- Music Assistant version differs from the supported one.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST maintain an authenticated, persistent connection to the configured Music Assistant server.
- **FR-002**: System MUST translate player app commands (play, pause, stop, next, previous, seek, volume, mute, shuffle, repeat) into Music Assistant actions on the selected player.
- **FR-003**: System MUST forward Music Assistant state changes (playback, current track, progress, queue, volume, player availability) to all connected player apps in real time.
- **FR-004**: System MUST send the full current state to a player app upon connect or reconnect.
- **FR-005**: System MUST support library search and queue add, remove, and reorder operations on behalf of player apps.
- **FR-006**: System MUST require a valid guest session for every player app request and MUST restrict each guest to the actions their invitation privileges allow. Requests with an invalid token or missing privilege are no-ops (`applied: false`) or return empty data, and never reach Music Assistant.
- **FR-007**: System MUST validate all player app messages and reject malformed ones with a descriptive error (HTTP 422 or a WebSocket `result` with `status: "error"`).
- **FR-008**: System MUST return a clear success or failure result for every command, including a timeout when Music Assistant does not respond.
- **FR-009**: System MUST reconnect automatically to Music Assistant with increasing delay and resynchronize state after recovery.
- **FR-010**: System MUST expose Music Assistant connection status to player apps and administrators.
- **FR-011**: System MUST expose only a defined, limited set of Music Assistant capabilities to guests and MUST NOT leak Music Assistant credentials or administrative functions.
- **FR-012**: The Music Assistant address and credentials are configured through the add-on options `ma_url` and `ma_token`; guests control a single default player (per-player restriction is out of scope for now).
- **FR-013**: System MUST log connection events, command outcomes, and errors without recording secrets.
- **FR-014**: System MUST isolate misbehaving or slow player app connections so they do not affect other guests or the Music Assistant connection.

### Key Entities

- **Music Assistant Connection**: The link to the server; has address, credentials, status, and last-synchronized time.
- **Player**: A Music Assistant playback target; has identity, name, availability, playback state, volume, and guest-access flag.
- **Queue Item**: A track in a player's queue; has position, media details, and who added it.
- **Guest Session**: An authenticated player app connection; has identity, permitted players, and permitted actions.
- **Command**: A guest-requested action; has type, target player, parameters, and outcome.
- **State Update**: A change notification sent to player apps; has affected player and new values.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 95% of playback commands show their effect in the player app within 1 second under normal home-network conditions.
- **SC-002**: Changes made directly in Music Assistant appear in all connected player apps within 2 seconds.
- **SC-003**: After a Music Assistant outage of up to 5 minutes, control and live state resume within 30 seconds of its return without manual restarts.
- **SC-004**: At least 20 player apps can be connected at once without noticeable delay in commands or updates.
- **SC-005**: 100% of unauthenticated or unauthorized requests are refused and never reach Music Assistant.
- **SC-006**: A guest can find a track and add it to the queue in under 30 seconds.
- **SC-007**: Every command that fails because of Music Assistant (rejection, timeout, outage) reports an error or `unavailable` status; authorization denials are deliberate silent no-ops.

## Assumptions

- A single Music Assistant server is configured per deployment.
- Guest identity and access follow the existing invitation and device access-token mechanisms from earlier features.
- Administrators configure the Music Assistant connection through the add-on options `ma_url` and `ma_token`.
- Music Assistant is reachable on the local network and exposes its standard real-time interface.
- Audio streaming stays inside Music Assistant; this feature handles control, state, and metadata only.
- Cover art and track metadata are provided as references Music Assistant supplies; no media is stored by the backend.
- Management of Music Assistant providers, library, and settings is out of scope.
