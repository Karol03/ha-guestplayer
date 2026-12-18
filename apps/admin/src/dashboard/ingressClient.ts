import type { InvitationCreateResponse } from "@guestplayer/shared";
import { buildInvitationUrl } from "../services/invitationUrl";

type IngressMessage = { type: string; slug: string };

export interface DashboardHass {
  connected: boolean;
  user?: { id: string; is_admin: boolean } | null;
  debugConnection?: boolean;
  connection?: { sendMessagePromise?(message: IngressMessage): Promise<unknown> };
  callWS(message: IngressMessage): Promise<unknown>;
}

export interface DashboardInvitation {
  url: string;
  expiresAt: string;
}

export class InvitationFailure extends Error {}

const ingressPath = "/api/hassio_ingress/";
const ingressBase = /^(\/api\/hassio_ingress\/[A-Za-z0-9_-]+)(?:\/(?:admin\/?)?)?$/;
const unavailable = "Could not open GuestPlayer Ingress. Check the add-on is running and open its Home Assistant panel.";
const denied = "Access denied. Use an authorized Home Assistant administrator and check the GuestPlayer allow-list.";
const creationUnconfirmed = "Could not confirm invitation creation. Check GuestPlayer before generating another.";
const creationErrors: Partial<Record<number, string>> = {
  401: denied,
  403: denied,
  409: "Fast invitations are disabled. Enable them in GuestPlayer settings.",
  422: "Check the guest-facing HTTPS address in the GuestPlayer add-on configuration.",
  503: "GuestPlayer is unavailable. Check the add-on and its fast invitation settings.",
};

async function ingressCommand<T>(hass: DashboardHass, type: string, slug: string): Promise<Partial<T> | null> {
  try {
    const message = { type, slug };
    // HA's callWS wrapper can log responses when connection debugging is enabled.
    if (hass.connection?.sendMessagePromise) {
      return await hass.connection.sendMessagePromise(message) as Partial<T> | null;
    }
    if (hass.debugConnection) throw new InvitationFailure(unavailable);
    return await hass.callWS(message) as Partial<T> | null;
  } catch (error) {
    const code = (error as { code?: unknown } | null)?.code;
    throw new InvitationFailure(code === "unauthorized" ? denied : unavailable);
  }
}

export async function createFastInvitation(
  hass: DashboardHass,
  slug: string,
  userId: string,
  signal: AbortSignal,
): Promise<DashboardInvitation> {
  const info = await ingressCommand<{ slug: string; ingress_url: string }>(hass, "supervisor/ingress/info", slug);
  signal.throwIfAborted();
  // Supervisor returns an origin-relative path. Only allow the ingress token and optional admin entry.
  const base = info?.slug === slug && typeof info.ingress_url === "string" && ingressBase.exec(info.ingress_url)?.[1];
  if (!base) throw new InvitationFailure(unavailable);
  const endpoint = new URL(`${base}/api/v1/admin/invitations/fast`, location.origin);

  const sessionResult = await ingressCommand<{ session: string }>(hass, "supervisor/ingress/session", slug);
  signal.throwIfAborted();
  const session = sessionResult?.session;
  if (typeof session !== "string" || !/^[A-Za-z0-9_-]+$/.test(session)) throw new InvitationFailure(unavailable);
  document.cookie = `ingress_session=${session};Path=${ingressPath};SameSite=Strict${location.protocol === "https:" ? ";Secure" : ""}`;

  return postFastInvitation(endpoint, userId, signal);
}

export async function postFastInvitation(
  endpoint: URL,
  userId: string,
  signal: AbortSignal,
): Promise<DashboardInvitation> {
  try {
    const response = await fetch(endpoint.href, {
      method: "POST",
      mode: "same-origin",
      credentials: "same-origin",
      redirect: "error",
      cache: "no-store",
      headers: {
        "Content-Type": "application/json",
        "X-GuestPlayer-CSRF": "1",
        "X-GuestPlayer-Expected-User": userId,
      },
      body: "{}",
      signal,
    });
    signal.throwIfAborted();
    if (!response.ok) throw new InvitationFailure(creationErrors[response.status] ?? creationUnconfirmed);
    const { token, public_url, invitation } = await response.json() as Partial<InvitationCreateResponse>;
    signal.throwIfAborted();
    const expiresAt = invitation?.end_at;
    if (typeof token !== "string" || !token || typeof public_url !== "string" ||
        typeof expiresAt !== "string" || !Number.isFinite(Date.parse(expiresAt))) {
      throw new InvitationFailure(creationUnconfirmed);
    }
    const publicUrl = new URL(public_url);
    if (publicUrl.protocol !== "https:" || publicUrl.username || publicUrl.password || publicUrl.search || publicUrl.hash) {
      throw new InvitationFailure(creationUnconfirmed);
    }
    return { url: buildInvitationUrl(token, public_url), expiresAt };
  } catch (error) {
    if (error instanceof InvitationFailure) throw error;
    throw new InvitationFailure(creationUnconfirmed);
  }
}
