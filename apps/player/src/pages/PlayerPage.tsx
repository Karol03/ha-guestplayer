import type { TokenMarker } from "@guestplayer/shared";
import { useEffect, useRef, useState } from "react";
import { NowPlaying } from "../components/NowPlaying";
import { PlaybackControls } from "../components/PlaybackControls";
import { QueueView } from "../components/QueueView";
import { SearchAdd } from "../components/SearchAdd";
import { useMessages } from "../localization/LocaleProvider";
import { connectPlayback } from "../services/playbackSocket";
import { can, getPlayerState, getSession, performAction } from "../services/playerApi";
import type { MaState, Privilege } from "../services/playerApi";

// After any action the next ones are ignored for a moment (the server enforces a slightly shorter pause).
export const ACTION_COOLDOWN_MS = 1000;
const isUnauthorized = (error: unknown) => (error as { status?: number })?.status === 401;

export function PlayerPage() {
  const text = useMessages();
  const [privileges, setPrivileges] = useState<Privilege[]>([]);
  const [marker, setMarker] = useState<TokenMarker | null>(null);
  const [session, setSession] = useState<"loading" | "ok" | "none">("loading");
  const [ma, setMa] = useState<MaState | null>(null);
  const [socketUp, setSocketUp] = useState(false);
  const [error, setError] = useState<"refreshFailed" | "actionFailed" | "actionUnavailable" | null>(null);
  const [accessEnded, setAccessEnded] = useState(false);
  const lastAction = useRef(-Infinity);

  useEffect(() => {
    let stateVersion = 0;
    const refresh = () => {
      const requestVersion = ++stateVersion;
      getPlayerState().then(state => {
        if (requestVersion !== stateVersion) return;
        setMa(state);
        setError(null);
      }).catch(e => {
        if (requestVersion !== stateVersion) return;
        if (isUnauthorized(e)) setAccessEnded(true);
        else setError("refreshFailed");
      });
    };
    getSession().then(s => { setPrivileges(s.privileges ?? []); setMarker(s.marker ?? null); setSession("ok"); })
      .catch(e => { if (isUnauthorized(e)) setAccessEnded(true); setSession("none"); });
    refresh();
    const connection = connectPlayback({
      onOpen: () => { setSocketUp(true); refresh(); },
      onClose: code => { setSocketUp(false); if (code === 4401) setAccessEnded(true); },
      onMessage: data => {
        if (data.type === "state") {
          stateVersion++;
          setMa(data as unknown as MaState);
        } else if (data.type === "connection") setMa(prev => prev && { ...prev, connection: { ...prev.connection, status: data.status as MaState["connection"]["status"] } });
      },
    });
    return () => { stateVersion++; connection.close(); };
  }, []);

  async function send(name: string, params: Record<string, unknown>): Promise<boolean> {
    try {
      const result = await performAction(name, params);
      // The server's own cooldown: the action was ignored, which is not worth an error.
      if (result.status === "rate_limited") return false;
      if (!result.applied && result.status !== "ok") {
        setError(result.status === "unavailable" ? "actionUnavailable" : "actionFailed");
        return false;
      }
      setError(null);
      return true;
    } catch (e) {
      if (isUnauthorized(e)) setAccessEnded(true);
      else setError("actionFailed");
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

  if (accessEnded || session === "none") return <main className="player">
    <p role="alert">{accessEnded ? text.accessEnded : text.invitationRequired}</p>
  </main>;
  const online = socketUp && ma?.connection.status === "connected";
  const disabled = !online;
  const onAction = (name: string, params?: Record<string, unknown>) => void action(name, params);
  return <main className="player">
    {session === "loading" && <p role="status">{text.loading}</p>}
    {!socketUp && session === "ok" && <p role="status" className="banner">{text.offline}</p>}
    {error && <p role="alert" className="banner">{text[error]}</p>}
    <NowPlaying state={ma} canSeek={can(privileges, "seek")} disabled={disabled}
      onSeek={position => action("seek", { position_seconds: position })} />
    <PlaybackControls privileges={privileges} player={ma?.player ?? null} disabled={disabled} onAction={action} />
    {can(privileges, "search") && <SearchAdd marker={marker} canAdd={can(privileges, "queue_add")} disabled={disabled} onAction={onAction} />}
    {can(privileges, "queue_visibility")
      ? <QueueView privileges={privileges} queue={ma?.queue ?? []} disabled={disabled} onAction={onAction} />
      : can(privileges, "queue_clear") && <button className="clear-queue" disabled={disabled} onClick={() => onAction("clear_queue")}>{text.clearQueue}</button>}
  </main>;
}
