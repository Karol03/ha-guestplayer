import type { InvitationCreateResponse } from "@guestplayer/shared";
import { buildInvitationUrl } from "../services/invitationUrl";
import { MAX_INVITATION_GROUPS } from "../invitationLimits";

type IngressMessage =
  | { type: "supervisor/ingress/info" | "supervisor/ingress/session"; slug: string }
  | { type: "supervisor/api"; endpoint: string; method: "get" | "post" };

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
const denied = "Access denied. Check the GuestPlayer Admin only setting and administrator allow-list.";
const creationUnconfirmed = "Could not confirm invitation creation. Check GuestPlayer before generating another.";
const creationErrors: Partial<Record<number, string>> = {
  401: denied,
  403: denied,
  409: "Fast invitations are disabled. Enable them in GuestPlayer settings.",
  422: "Check the guest-facing HTTPS address in the GuestPlayer add-on configuration.",
  503: "GuestPlayer is unavailable. Check the add-on and its fast invitation settings.",
};

function commandErrorCode(error: unknown): unknown {
  return (error as { code?: unknown } | null)?.code;
}

async function ingressCommand<T>(
  hass: DashboardHass,
  preferred: IngressMessage,
  legacy: IngressMessage,
  signal: AbortSignal,
): Promise<Partial<T> | null> {
  const request = async (message: IngressMessage) => {
    signal.throwIfAborted();
    // HA's callWS wrapper can log responses when connection debugging is enabled.
    if (hass.connection?.sendMessagePromise) {
      return hass.connection.sendMessagePromise(message);
    }
    if (hass.debugConnection) throw new InvitationFailure(unavailable);
    return hass.callWS(message);
  };
  try {
    return await request(preferred).catch((error: unknown) => {
      if (commandErrorCode(error) !== "unknown_command") throw error;
      return request(legacy);
    }) as Partial<T> | null;
  } catch (error) {
    signal.throwIfAborted();
    throw new InvitationFailure(commandErrorCode(error) === "unauthorized" ? denied : unavailable);
  }
}

export async function createFastInvitation(
  hass: DashboardHass,
  slug: string,
  userId: string,
  signal: AbortSignal,
): Promise<DashboardInvitation> {
  const info = await ingressCommand<{ slug: string; ingress_url: string }>(
    hass,
    { type: "supervisor/ingress/info", slug },
    { type: "supervisor/api", endpoint: `/addons/${encodeURIComponent(slug)}/info`, method: "get" },
    signal,
  );
  signal.throwIfAborted();
  // Supervisor returns an origin-relative path. Only allow the ingress token and optional admin entry.
  const base = info?.slug === slug && typeof info.ingress_url === "string" && ingressBase.exec(info.ingress_url)?.[1];
  if (!base) throw new InvitationFailure(unavailable);
  const endpoint = new URL(`${base}/api/v1/admin/invitations/fast`, location.origin);

  const sessionResult = await ingressCommand<{ session: string }>(
    hass,
    { type: "supervisor/ingress/session", slug },
    { type: "supervisor/api", endpoint: "/ingress/session", method: "post" },
    signal,
  );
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
    if (response.status === 409) {
      const body = await response.json().catch(() => null);
      signal.throwIfAborted();
      if (body?.error?.code === "invitation_group_limit") {
        throw new InvitationFailure(`The limit of ${MAX_INVITATION_GROUPS} invitation groups was reached. Remove an invitation first.`);
      }
    }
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
