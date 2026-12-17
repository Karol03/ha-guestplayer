export async function apiClient<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api/v1${path}`, { credentials: "same-origin", ...init });
  if (!response.ok) throw Object.assign(new Error(`API request failed: ${response.status}`), { status: response.status });
  return response.json() as Promise<T>;
}
