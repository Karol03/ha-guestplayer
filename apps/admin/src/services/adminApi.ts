import { apiClient } from "./apiClient";
import type {
  AdminConfig,
  AdminDevice,
  AdminInvitation,
  AutoCleaningSettings,
  InvitationCreateRequest,
  InvitationCreateResponse,
} from "@guestplayer/shared";

export const getConfig = () => apiClient<{ configuration: AdminConfig }>("/config");
const putConfig = <Result>(body: object) => apiClient<Result>("/config", {
  method: "PUT", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
});
export const saveConfig = (body: Partial<AdminConfig>) => putConfig<{ status: string }>(body);
export type AutoCleaningChange = { enabled: boolean } | { delay_minutes: number; dashboard_delay_minutes: number };
export const saveAutoCleaning = (change: AutoCleaningChange) =>
  putConfig<{ status: string; auto_cleaning: AutoCleaningSettings }>({ auto_cleaning: change });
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
