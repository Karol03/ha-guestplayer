export type CollectionKind = "artist" | "album" | "track";
export type PlaybackStatus = "stopped" | "playing" | "paused" | "error";
export type PlaybackCommand = "play" | "pause" | "resume" | "stop" | "skip" | "seek" | "set_volume";
export interface CollectionItem {
  id: string; kind: CollectionKind; parent_id: string | null; title: string;
  duration_seconds: number | null; availability: "available" | "missing" | "unsupported";
  updated_at: string;
}
export interface PlaybackState {
  track_id: string | null; status: PlaybackStatus; position_seconds: number;
  position_at: string; volume: number; queue: string[]; error_code: string | null;
}
export interface PlaybackSnapshot { revision: number; state: PlaybackState; }
export interface ApiError { detail: string | { message: string; current?: PlaybackSnapshot }; }

export type InvitationPrivilege =
  | "playback_control"
  | "track_navigation"
  | "seek"
  | "volume"
  | "search"
  | "queue_add"
  | "queue_visibility"
  | "queue_edit"
  | "queue_clear";

export interface DeviceSummary {
  model: string | null;
  system: string | null;
  system_version: string | null;
  browser: string | null;
  browser_version: string | null;
}

export interface TokenMarker {
  color_id: number;
  mark_id: number;
}

export interface AdminDevice {
  id: string;
  name: string;
  key: string;
  invitation_id: string | null;
  active: boolean;
  created_at: string;
  device_summary: DeviceSummary | null;
  marker?: TokenMarker | null;
  deactivated_at?: string | null;
}

export interface AdminInvitation {
  id: string;
  source: "addon" | "dashboard" | "unknown";
  status: "active" | "inactive" | "full";
  start_at: string;
  end_at: string;
  usage_count: number;
  usage_limit: number;
  privileges: InvitationPrivilege[];
  deactivated_at?: string | null;
  created_at: string;
}

export interface InvitationCreateRequest {
  start_at: string;
  end_at: string;
  usage_limit: number;
  privileges: InvitationPrivilege[];
}

export interface InvitationCreateResponse {
  invitation: AdminInvitation;
  token: string;
  /** Public base URL of the guest player (add-on option public_url); invitations need it. */
  public_url: string;
}

export interface FastInvitationSettings {
  lifetime_minutes: number;
  usage_limit: number;
  privileges: InvitationPrivilege[];
}

export type FastInvitationPreset =
  | { enabled: false; settings: FastInvitationSettings | null }
  | { enabled: true; settings: FastInvitationSettings };

export type AutoCleaningSettings =
  | { enabled: false; delay_minutes: number | null; dashboard_delay_minutes: number | null }
  | { enabled: true; delay_minutes: number; dashboard_delay_minutes: number };

export interface AdminConfig {
  public_player_enabled: boolean;
  allowed_admin_ids?: string[];
  fast_invitation: FastInvitationPreset;
  auto_cleaning: AutoCleaningSettings;
}
