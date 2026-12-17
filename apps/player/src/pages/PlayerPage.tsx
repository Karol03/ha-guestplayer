import { useEffect, useState } from "react";
import { NowPlaying } from "../components/NowPlaying";
import { PlaybackControls } from "../components/PlaybackControls";
import { QueueView } from "../components/QueueView";
import { SearchAdd } from "../components/SearchAdd";
import { connectPlayback } from "../services/playbackSocket";
import { can, getPlayerState, getSession, performAction } from "../services/playerApi";
import type { MaState, Privilege } from "../services/playerApi";

const ACCESS_ENDED = "Your access has ended. Ask the host for a new invitation link.";
const isUnauthorized = (error: unknown) => (error as { status?: number })?.status === 401;

export function PlayerPage() {
  const [privileges, setPrivileges] = useState<Privilege[]>([]);
  const [session, setSession] = useState<"loading" | "ok" | "none">("loading");
  const [ma, setMa] = useState<MaState | null>(null);
  const [socketUp, setSocketUp] = useState(false);
  const [error, setError] = useState("");
  const [accessEnded, setAccessEnded] = useState(false);

  useEffect(() => {
    let stateVersion = 0;
    const refresh = () => {
      const requestVersion = ++stateVersion;
      getPlayerState().then(state => {
        if (requestVersion !== stateVersion) return;
        setMa(state);
        setError("");
      }).catch(e => {
        if (requestVersion !== stateVersion) return;
        if (isUnauthorized(e)) setAccessEnded(true);
        else setError("Couldn't refresh the player. Please try again.");
      });
    };
    getSession().then(s => { setPrivileges(s.privileges ?? []); setSession("ok"); })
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

  async function action(name: string, params: Record<string, unknown> = {}) {
    try {
      const result = await performAction(name, params);
      if (!result.applied && result.status !== "ok") setError(result.message ?? "That didn't work. Please try again.");
      else setError("");
    } catch (e) {
      if (isUnauthorized(e)) setAccessEnded(true);
      else setError("That didn't work. Please try again.");
    }
  }

  if (accessEnded) return <main className="player"><p role="alert">{ACCESS_ENDED}</p></main>;
  if (session === "none") return <main className="player"><p role="alert">You need an active invitation to use the player. Ask the host for access.</p></main>;
  const online = socketUp && ma?.connection.status === "connected";
  const disabled = !online;
  const onAction = (name: string, params?: Record<string, unknown>) => void action(name, params);
  return <main className="player">
    {session === "loading" && <p role="status">Loading player...</p>}
    {!socketUp && session === "ok" && <p role="status" className="banner">You're offline. Reconnecting...</p>}
    {error && <p role="alert" className="banner">{error}</p>}
    <NowPlaying state={ma} canSeek={can(privileges, "seek")} disabled={disabled}
      onSeek={position => action("seek", { position_seconds: position })} />
    <PlaybackControls privileges={privileges} player={ma?.player ?? null} disabled={disabled} onAction={action} />
    {can(privileges, "search") && <SearchAdd canAdd={can(privileges, "queue_add")} disabled={disabled} onAction={onAction} />}
    {can(privileges, "queue_visibility")
      ? <QueueView privileges={privileges} queue={ma?.queue ?? []} disabled={disabled} onAction={onAction} />
      : can(privileges, "queue_clear") && <button className="clear-queue" disabled={disabled} onClick={() => onAction("clear_queue")}>Clear queue</button>}
  </main>;
}
