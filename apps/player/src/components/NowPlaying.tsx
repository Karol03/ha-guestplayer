import type { MaState } from "../services/playerApi";

const MESSAGES: Record<string, string> = {
  unavailable: "Playback unavailable: reconnecting to Music Assistant...",
  auth_failed: "Playback unavailable.",
  unconfigured: "Playback is not configured.",
  connecting: "Connecting to Music Assistant...",
};

const format = (seconds: number) => {
  const total = Math.max(0, Math.floor(seconds));
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`;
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
  return <>
    <section aria-label="Now playing" className="now-playing">
      {status !== "connected" && <p role="status">{MESSAGES[status]}</p>}
      {status === "connected" && (track
        ? <>
          <div className="cover-placeholder" data-testid="cover-placeholder" aria-hidden="true">♪</div>
          <p className="track-title">{track.title ?? "Unknown title"}</p>
          <p className="track-artist">{track.artist ?? "Unknown artist"}</p>
        </>
        : <p>Nothing playing. Add a track using search, or ask the host to start music.</p>)}
    </section>
    {track && duration != null && duration > 0 && <section aria-label="Track progress" className="progress">
      <span>{format(track.position_seconds)}</span>
      {canSeek
        ? <input type="range" aria-label="Seek" min={0} max={duration} step={1} disabled={disabled}
          value={Math.min(track.position_seconds, duration)} onChange={event => onSeek(Number(event.target.value))} />
        : <progress max={duration} value={track.position_seconds} />}
      <span>{format(duration)}</span>
    </section>}
  </>;
}
