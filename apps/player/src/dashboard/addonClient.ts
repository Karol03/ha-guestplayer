import { IngressError, openIngress, type IngressHass } from "@guestplayer/shared/ingress";
import type { ActionResult, MaState, SearchResults } from "../services/playerApi";

const API = "/api/v1/dashboard";

export class RequestFailed extends Error {
  constructor(readonly status: number) {
    super(`request failed: ${status}`);
  }
}

/** True when trying again cannot help: the user may not use GuestPlayer. */
export const isDenied = (error: unknown) =>
  error instanceof IngressError ? error.code === "denied" : error instanceof RequestFailed && error.status === 403;

/** A short cause for the offline message: the HTTP status, or the step that failed. */
export const failureCode = (error: unknown) =>
  error instanceof RequestFailed ? `HTTP ${error.status}` : error instanceof IngressError ? "ingress" : "network";

/** The add-on's player API, reached through ingress as the signed-in Home Assistant user. */
export class AddonClient {
  #base?: string;
  #opening?: Promise<string>;

  constructor(private getHass: () => IngressHass, private slug: string, private signal: AbortSignal) {}

  // Concurrent requests share one new session.
  #open(): Promise<string> {
    return this.#opening ??= openIngress(this.getHass(), this.slug, this.signal)
      .then(base => this.#base = base)
      .finally(() => { this.#opening = undefined; });
  }

  async #request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const used = this.#base ?? await this.#open();
    const send = (base: string) => fetch(`${base}${API}${path}`, {
      ...init, mode: "same-origin", credentials: "same-origin", redirect: "error", cache: "no-store",
      signal: this.signal,
    });
    let response = await send(used);
    // Ingress sessions end when unused, for example while the dashboard was in the background.
    if (response.status === 401) response = await send(await this.#open());
    if (!response.ok) throw new RequestFailed(response.status);
    return await response.json() as T;
  }

  state = () => this.#request<MaState>("/state");
  search = (query: string) => this.#request<SearchResults>(`/search?q=${encodeURIComponent(query)}`);
  artworkUrl = (resultId: string) =>
    this.#base && `${this.#base}${API}/search-artwork/${encodeURIComponent(resultId)}`;
  perform = (action: string, params: Record<string, unknown>) => this.#request<ActionResult>("/actions", {
    method: "POST", headers: { "Content-Type": "application/json", "X-GuestPlayer-CSRF": "1" },
    body: JSON.stringify({ action, params }),
  });
}
