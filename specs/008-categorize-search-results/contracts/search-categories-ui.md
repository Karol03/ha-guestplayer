# Contract: Guestplayer Search Categories

## Navigation

- Show **Songs**, **Artists**, **Playlists** in that order after a successful search. On a fresh player view, **Songs is selected**, even when it has no matches and another category does.
- Show one active tab panel. Mark the tab visually selected, expose selection to assistive technology, and associate each tab with its panel. Give the tablist a localized accessible name.
- Click or tap a tab to activate it. Tab enters at the active tab; Left/Right moves and activates with wraparound, and Home/End activates the first/last tab. The active tab is the tab stop; Tab continues into or past the panel in ordinary focus order.
- Changing categories or UI language does not resubmit the search. Changing the query retains the selected category in the current view and makes previous results ineligible for display. A reload starts with Songs.

## Results and Feedback

| State | Expected presentation |
|---|---|
| Before first search or after clearing | No previous results and no no-results message. |
| Loading | Existing localized loading status, no stale results. |
| Selected category has matches | Show only those matches, with original media text. |
| Selected category empty, another populated | Identify the active category as empty and allow direct navigation to either other category. |
| All supported categories empty, including album-only responses | Show search-wide no-results feedback, not a category-specific empty message. |
| Search failed | Show existing localized search-error feedback, not empty feedback or old results. |

Use the active English or Polish player locale for category labels, accessible names, and feedback. Do not translate catalog text or typed search input. The [search API contract](player-search-api.md) specifies how results and errors are delivered.

## Actions

Only guests with search permission see the search interface. Queue-enabled guests can use the existing Add action from Songs or Playlists when the player is available; adding places the selected item at the end of the queue. Keep existing disabled behavior when unavailable. No Add, Play, or navigation action is introduced for artists.
