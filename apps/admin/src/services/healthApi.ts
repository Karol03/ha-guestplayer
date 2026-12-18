import { apiClient } from "./apiClient";
export interface AdminHealth {
  service?: string;
  music_assistant?: {
    status?: string;
    last_synced_at?: string | null;
    updated_at?: string | null;
  };
}

export const getHealth = () => apiClient<AdminHealth>("/health");
export const getEvents = () => apiClient<unknown>("/events");
