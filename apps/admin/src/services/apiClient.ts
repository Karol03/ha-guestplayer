// The admin app is served under Home Assistant ingress (/api/hassio_ingress/<token>/admin/),
// so API calls must be relative to the page, never absolute to the HA origin.
export const ADMIN_API_BASE = "../api/v1/admin";

export async function apiClient<T>(path: string, init?: RequestInit): Promise<T> {
  if (!["GET", "HEAD", "OPTIONS"].includes((init?.method ?? "GET").toUpperCase())) {
    const headers = new Headers(init?.headers);
    headers.set("X-GuestPlayer-CSRF", "1");
    init = { ...init, headers };
  }
  const response = await fetch(`${ADMIN_API_BASE}${path}`, init);
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { error?: { message?: string } } | null;
    throw new Error(body?.error?.message || `Admin API request failed: ${response.status}`);
  }
  return response.json() as Promise<T>;
}
