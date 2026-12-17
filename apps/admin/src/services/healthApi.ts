import { apiClient } from "./apiClient";
export const getHealth = () => apiClient<unknown>("/health");
export const getEvents = () => apiClient<unknown>("/events");
