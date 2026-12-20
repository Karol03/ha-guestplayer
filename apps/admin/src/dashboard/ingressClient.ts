import type { InvitationCreateResponse } from "@guestplayer/shared";
import { IngressError, openIngress, type IngressHass } from "@guestplayer/shared/ingress";
import { buildInvitationUrl } from "../services/invitationUrl";
import { MAX_INVITATION_GROUPS } from "../invitationLimits";

export interface DashboardHass extends IngressHass {
  user?: { id: string; is_admin: boolean } | null;
}

export interface DashboardInvitation {
  url: string;
  expiresAt: string;
}

export class InvitationFailure extends Error {}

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

export async function createFastInvitation(
  hass: DashboardHass,
  slug: string,
  userId: string,
  signal: AbortSignal,
): Promise<DashboardInvitation> {
  const base = await openIngress(hass, slug, signal).catch((error: unknown) => {
    throw error instanceof IngressError ? new InvitationFailure(error.code === "denied" ? denied : unavailable) : error;
  });
  return postFastInvitation(new URL(`${base}/api/v1/admin/invitations/fast`), userId, signal);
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
