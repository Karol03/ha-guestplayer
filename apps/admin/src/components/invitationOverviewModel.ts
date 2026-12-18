import type { AdminDevice, AdminInvitation, InvitationPrivilege } from "@guestplayer/shared";
import type { AdminOverview } from "../services/useAdminOverview";

export const privilegeLabels: Record<InvitationPrivilege, string> = {
  playback_control: "Playback control",
  track_navigation: "Track navigation",
  seek: "Seek",
  volume: "Volume",
  search: "Search",
  queue_add: "Add to queue",
  queue_visibility: "Queue visibility",
  queue_edit: "Reorder queue",
  queue_clear: "Remove items and clear queue",
};

export function groupInvitations({ invitations, devices }: AdminOverview) {
  const groups = invitations.map((invitation) => ({ invitation, devices: [] as AdminDevice[] }));
  const byId = new Map(groups.map((group) => [group.invitation.id, group.devices]));
  const unmatched: AdminDevice[] = [];
  for (const device of devices) {
    (byId.get(device.invitation_id ?? "") ?? unmatched).push(device);
  }
  return { groups, unmatched };
}

export function invitationStatus(invitation: AdminInvitation, now: number) {
  if (invitation.deactivated_at) return "Inactive";
  if (Date.parse(invitation.start_at) > now) return "Scheduled";
  if (Date.parse(invitation.end_at) <= now) return "Expired";
  return { active: "Active", full: "Full", inactive: "Inactive" }[invitation.status];
}

export function invitationAction(invitation: AdminInvitation, now = Date.now()) {
  if (invitation.status === "active") return "deactivate" as const;
  if (invitation.status === "full" || invitation.deactivated_at || Date.parse(invitation.start_at) > now) {
    return "delete" as const;
  }
  return null;
}

export function formatValidity(value: string, compact = false) {
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return "Unknown date";
  return compact
    ? date.toLocaleString(undefined, { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })
    : date.toLocaleString();
}

export function deviceName(device: AdminDevice) {
  return device.device_summary ? device.device_summary.model || "Unknown" : device.name;
}

export function deviceDescription(device: AdminDevice) {
  const name = deviceName(device);
  const summary = device.device_summary;
  if (!summary) return name;
  const system = summary.system
    ? [summary.system, summary.system_version].filter(Boolean).join(" ")
    : "Unknown";
  return [name, system, summary.browser || "Unknown"].join(" \u00b7 ");
}

export function deviceIcon(device: AdminDevice) {
  switch (device.device_summary?.system?.toLowerCase()) {
    case "windows":
    case "macos":
    case "linux":
    case "chrome os":
      return "computer";
    case "ipados":
      return "tablet";
    default:
      return "device";
  }
}

export function formatJoined({ invitation_id, created_at }: AdminDevice) {
  if (!invitation_id || !/^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$/.test(created_at)) {
    return "Unknown join time";
  }
  const date = new Date(created_at);
  const calendarDate = new Date(`${created_at.slice(0, 10)}T00:00:00Z`);
  if (!Number.isFinite(date.getTime()) || calendarDate.getUTCDate() !== Number(created_at.slice(8, 10))) {
    return "Unknown join time";
  }
  const pad = (part: number) => String(part).padStart(2, "0");
  return `${pad(date.getHours())}:${pad(date.getMinutes())} ${pad(date.getDate())}-${pad(date.getMonth() + 1)}-${String(date.getFullYear()).padStart(4, "0")}`;
}
