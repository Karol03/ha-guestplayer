import type { CSSProperties } from "react";
import type { MaState } from "../services/playerApi";

const MESSAGES: Record<string, string> = {
  unavailable: "Playback unavailable: reconnecting to Music Assistant...",
  auth_failed: "Playback unavailable.",
  unconfigured: "Playback is not configured.",
  connecting: "Connecting to Music Assistant...",
};

const format = (seconds: number) => {
  const total = Math.max(0, Math.floor(seconds));
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
};

interface Props {
  state: MaState | null;
  canSeek: boolean;
  disabled: boolean;
  onSeek: (position: number) => void;
}

export function NowPlaying({ state, canSeek, disabled, onSeek }: Props) {
  const status = state?.connection.status ?? "connecting";
  const track = state?.track;
  const duration = track?.duration;
  const title = track?.title || "Unknown title";
  return <>
    <section aria-label="Now playing" className="now-playing">
      {status !== "connected" && <p role="status">{MESSAGES[status]}</p>}
      {status === "connected" && (track
        ? <>
          <h1 className={title.length > 5 ? "track-title long" : "track-title"}>{title}</h1>
          <p className="track-artist">{track.artist || "Unknown artist"}</p>
        </>
        : <p>Nothing playing. Add a track using search, or ask the host to start music.</p>)}
    </section>
    {track && duration != null && duration > 0 && <section aria-label="Track progress" className="progress">
      {canSeek
        ? <input type="range" aria-label="Seek" min={0} max={duration} step={1} disabled={disabled}
          style={{ "--percent": `${100 * Math.min(1, Math.max(0, track.position_seconds / duration))}%` } as CSSProperties}
          value={Math.min(track.position_seconds, duration)} onChange={event => onSeek(Number(event.target.value))} />
        : <progress aria-label="Playback position" max={duration} value={track.position_seconds} />}
      <div className="times">
        <span>{format(track.position_seconds)}</span>
        <span>{format(duration)}</span>
      </div>
    </section>}
  </>;
}
