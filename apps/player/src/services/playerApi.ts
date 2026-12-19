import type { InvitationPrivilege, TokenMarker } from "@guestplayer/shared";
import { apiClient } from "./apiClient";

export type Privilege = InvitationPrivilege;
export type ConnectionStatus = "unconfigured" | "connecting" | "connected" | "unavailable" | "auth_failed";
export type ArtworkSource = "spotify" | "youtube" | "apple_music" | "tidal" | "local_library";
export interface QueueItem {
  queue_item_id: string; position: number; title: string | null; artist: string | null; marker?: TokenMarker;
}
export interface SearchItem {
  result_id: string;
  can_queue: boolean;
  title: string | null;
  artist: string | null;
  has_artwork?: true;
  artwork_source?: ArtworkSource;
}
export interface SearchResults {
  tracks: SearchItem[];
  artists: SearchItem[];
  albums: SearchItem[];
  playlists: SearchItem[];
}
export interface MaState {
  connection: { status: ConnectionStatus; last_synced_at: string | null };
  player: { name: string | null; state: "playing" | "paused" | "idle"; volume: number | null; muted: boolean } | null;
  track: { title: string | null; artist: string | null; album: string | null; duration: number | null; position_seconds: number } | null;
  queue: QueueItem[];
}
export interface ActionResult { applied: boolean; status: "ok" | "unavailable" | "error" | "rate_limited"; message?: string }

export const getSession = () => apiClient<{ privileges: Privilege[]; marker?: TokenMarker | null }>("/session");
export const can = (privileges: Privilege[], privilege: Privilege) => privileges.includes(privilege);
export const getPlayerState = () => apiClient<MaState>("/player/state");
export const searchMusic = (q: string) =>
  apiClient<SearchResults>(`/player/search?q=${encodeURIComponent(q)}`);
export const searchArtworkUrl = (resultId: string) =>
  `/api/v1/player/search-artwork/${encodeURIComponent(resultId)}`;
export const performAction = (action: string, params: Record<string, unknown> = {}) =>
  apiClient<ActionResult>("/player/actions", {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ action, params }),
  });
