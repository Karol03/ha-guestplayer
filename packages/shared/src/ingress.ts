// Reaches the add-on from a Home Assistant dashboard, as the signed-in user and without a token.

type IngressMessage =
  | { type: "supervisor/ingress/info" | "supervisor/ingress/session"; slug: string }
  | { type: "supervisor/api"; endpoint: string; method: "get" | "post" };

export interface IngressHass {
  connected: boolean;
  debugConnection?: boolean;
  connection?: { sendMessagePromise?(message: IngressMessage): Promise<unknown> };
  callWS(message: IngressMessage): Promise<unknown>;
}

export class IngressError extends Error {
  constructor(readonly code: "denied" | "unavailable") {
    super(`ingress ${code}`);
  }
}

const ingressPath = "/api/hassio_ingress/";
// Supervisor joins "<token>/" and the entry "/admin/" as they are, which doubles the slash.
const ingressBase = /^(\/api\/hassio_ingress\/[A-Za-z0-9_-]+)(?:\/{1,2}(?:admin\/?)?)?$/;
export const ADDON_SLUG = /^[a-z0-9][a-z0-9_-]*$/;

function commandErrorCode(error: unknown): unknown {
  return (error as { code?: unknown } | null)?.code;
}

async function ingressCommand<T>(
  hass: IngressHass,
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
    if (hass.debugConnection) throw new IngressError("unavailable");
    return hass.callWS(message);
  };
  try {
    return await request(preferred).catch((error: unknown) => {
      if (commandErrorCode(error) !== "unknown_command") throw error;
      return request(legacy);
    }) as Partial<T> | null;
  } catch (error) {
    signal.throwIfAborted();
    throw new IngressError(commandErrorCode(error) === "unauthorized" ? "denied" : "unavailable");
  }
}

/** Starts an ingress session for the add-on and returns its base URL, without a trailing slash. */
export async function openIngress(hass: IngressHass, slug: string, signal: AbortSignal): Promise<string> {
  const info = await ingressCommand<{ slug: string; ingress_url: string }>(
    hass,
    { type: "supervisor/ingress/info", slug },
    { type: "supervisor/api", endpoint: `/addons/${encodeURIComponent(slug)}/info`, method: "get" },
    signal,
  );
  signal.throwIfAborted();
  // Supervisor returns an origin-relative path. Only allow the ingress token and optional admin entry.
  const base = info?.slug === slug && typeof info.ingress_url === "string" && ingressBase.exec(info.ingress_url)?.[1];
  if (!base) throw new IngressError("unavailable");

  const sessionResult = await ingressCommand<{ session: string }>(
    hass,
    { type: "supervisor/ingress/session", slug },
    { type: "supervisor/api", endpoint: "/ingress/session", method: "post" },
    signal,
  );
  signal.throwIfAborted();
  const session = sessionResult?.session;
  if (typeof session !== "string" || !/^[A-Za-z0-9_-]+$/.test(session)) throw new IngressError("unavailable");
  document.cookie = `ingress_session=${session};Path=${ingressPath};SameSite=Strict${location.protocol === "https:" ? ";Secure" : ""}`;
  return `${location.origin}${base}`;
}
