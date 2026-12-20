import type { IngressHass } from "@guestplayer/shared/ingress";
import { useEffect, useRef, useState } from "react";
import { NowPlaying } from "../components/NowPlaying";
import { PlaybackControls } from "../components/PlaybackControls";
import { QueueView } from "../components/QueueView";
import { SearchAdd } from "../components/SearchAdd";
import { MessagesContext } from "../localization/LocaleProvider";
import { resolveLocale } from "../localization/locale";
import { messages } from "../localization/messages";
import { ACTION_COOLDOWN_MS } from "../pages/PlayerPage";
import type { MaState, Privilege } from "../services/playerApi";
import { AddonClient, failureCode, isDenied } from "./addonClient";

export interface Hass extends IngressHass {
  language?: string;
  locale?: { language?: string };
  user?: { id: string } | null;
  panels?: Record<string, unknown>;
}

export const POLL_MS = 2000;
// Music Assistant reports a change shortly after it confirms the action.
const AFTER_ACTION_MS = 300;

const cardMessages = {
  en: {
    ...messages.en,
    nothingPlaying: "Nothing playing. Add a track using search.",
    offline: "No connection to the GuestPlayer add-on. Reconnecting...",
    denied: "You don't have access to GuestPlayer. Check its Admin only setting and administrator list.",
    queue_add_limit: "That's too many tracks at once. You can add up to 20.",
    queue_full: "The queue is full.",
    device_queue_limit: "You already have the maximum number of tracks waiting.",
  },
  pl: {
    ...messages.pl,
    nothingPlaying: "Nic nie jest odtwarzane. Wyszukaj i dodaj utwór.",
    offline: "Brak połączenia z dodatkiem GuestPlayer. Trwa ponowne łączenie...",
    denied: "Nie masz dostępu do GuestPlayera. Sprawdź opcję „Admin only” i listę administratorów.",
    queue_add_limit: "Za dużo utworów naraz. Możesz dodać najwyżej 20.",
    queue_full: "Kolejka jest pełna.",
    device_queue_limit: "Masz już w kolejce maksymalną liczbę utworów.",
  },
};
type CardError = "actionFailed" | "actionUnavailable" | "queue_add_limit" | "queue_full" | "device_queue_limit";
const reported = new Set<string>(["queue_add_limit", "queue_full", "device_queue_limit"]);

const ALL: Privilege[] = ["playback_control", "track_navigation", "seek", "volume", "search",
  "queue_visibility", "queue_add", "queue_edit", "queue_clear"];

interface Connection { client: AddonClient; refresh: () => void }

export function DashboardPlayer({ hass, slug }: { hass: Hass; slug: string }) {
  const text = cardMessages[resolveLocale([], hass.locale?.language ?? hass.language)];
  const latest = useRef(hass);
  latest.current = hass;
  const [connection, setConnection] = useState<Connection | null>(null);
  const [state, setState] = useState<MaState | null>(null);
  const [link, setLink] = useState<"connecting" | "up" | "down" | "denied">("connecting");
  const [failure, setFailure] = useState("");
  const [error, setError] = useState<CardError | null>(null);
  const lastAction = useRef(-Infinity);

  useEffect(() => {
    if (!hass.connected) return;
    const stop = new AbortController();
    const client = new AddonClient(() => latest.current, slug, stop.signal);
    let timer: ReturnType<typeof setTimeout> | undefined;
    let version = 0;
    const refresh = async () => {
      clearTimeout(timer);
      const current = ++version;
      let next = POLL_MS;
      try {
        const received = await client.state();
        if (stop.signal.aborted || current !== version) return;
        setState(received);
        setLink("up");
      } catch (failure) {
        if (stop.signal.aborted || current !== version) return;
        if (isDenied(failure)) { setLink("denied"); return; }
        setLink("down");
        setFailure(failureCode(failure));
        next = 2 * POLL_MS;
      }
      // A hidden dashboard waits for visibilitychange instead.
      if (!document.hidden) timer = setTimeout(refresh, next);
    };
    const onVisible = () => { if (!document.hidden) void refresh(); };
    document.addEventListener("visibilitychange", onVisible);
    setConnection({ client, refresh: () => { clearTimeout(timer); timer = setTimeout(refresh, AFTER_ACTION_MS); } });
    void refresh();
    return () => {
      stop.abort();
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisible);
      setLink("connecting");
    };
  }, [slug, hass.connected, hass.user?.id]);

  async function send(name: string, params: Record<string, unknown>): Promise<boolean> {
    if (!connection) return false;
    try {
      const { applied, status } = await connection.client.perform(name, params);
      // The server's own cooldown: the action was ignored, which is not worth an error.
      if (status === "rate_limited") return false;
      if (!applied && status !== "ok") {
        setError(reported.has(status) ? status as CardError : status === "unavailable" ? "actionUnavailable" : "actionFailed");
        return false;
      }
      setError(null);
      connection.refresh();
      return true;
    } catch {
      setError("actionFailed");
      return false;
    }
  }

  // Returns null when the action is ignored because another one was sent moments ago.
  function action(name: string, params: Record<string, unknown> = {}): Promise<boolean> | null {
    const now = performance.now();
    if (now - lastAction.current < ACTION_COOLDOWN_MS) return null;
    lastAction.current = now;
    return send(name, params);
  }

  const onAction = (name: string, params?: Record<string, unknown>) => void action(name, params);
  const disabled = link !== "up" || state?.connection.status !== "connected";
  if (link === "denied") return <div className="player"><p role="alert" className="banner">{text.denied}</p></div>;
  return <MessagesContext.Provider value={text}>
    <div className="player">
      {(link === "down" || !hass.connected) && <p role="status" className="banner">{text.offline}{link === "down" && ` (${failure})`}</p>}
      {error && <p role="alert" className="banner">{text[error]}</p>}
      <NowPlaying state={state} canSeek disabled={disabled} onSeek={position => action("seek", { position_seconds: position })} />
      <PlaybackControls privileges={ALL} player={state?.player ?? null} disabled={disabled} onAction={action} />
      <SearchAdd marker={null} canAdd disabled={disabled} onAction={onAction}
        onSearch={connection?.client.search} artworkUrl={connection?.client.artworkUrl} />
      <QueueView privileges={ALL} queue={state?.queue ?? []} disabled={disabled} onAction={onAction} />
    </div>
  </MessagesContext.Provider>;
}
