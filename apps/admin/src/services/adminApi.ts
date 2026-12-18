import { apiClient } from "./apiClient";
import type {
  AdminDevice,
  AdminInvitation,
  InvitationCreateRequest,
  InvitationCreateResponse,
} from "@guestplayer/shared";

export interface AdminConfig { public_player_enabled: boolean; allowed_admin_ids: string[] }
export const getConfig = () => apiClient<{ configuration: AdminConfig }>("/config");
export const saveConfig = (body: Partial<AdminConfig>) => apiClient<{ status: string }>("/config", { method: "PUT", headers: {"content-type": "application/json"}, body: JSON.stringify(body) });
export const getDevices = () => apiClient<{ items: AdminDevice[] }>("/devices");
export const deactivateDevice = (id: string) => apiClient<{ status: string; device_id: string }>(
  `/devices/${encodeURIComponent(id)}/deactivate`,
  { method: "POST" },
);
export const getInvitations = () => apiClient<{ items: AdminInvitation[] }>("/invitations");
export const deactivateInvitation = (id: string) => apiClient<{ status: string; invitation_id: string }>(
  `/invitations/${encodeURIComponent(id)}/deactivate`,
  { method: "POST" },
);
export const deleteInvitation = (id: string) => apiClient<{ status: string; invitation_id: string }>(
  `/invitations/${encodeURIComponent(id)}`,
  { method: "DELETE" },
);
export const createInvitation = (body: InvitationCreateRequest) => apiClient<InvitationCreateResponse>(
  "/invitations",
  {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  },
);
