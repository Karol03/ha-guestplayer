import { useEffect, useState } from "react";
import type { CSSProperties } from "react";
import { useMessages } from "../localization/LocaleProvider";
import type { MaState } from "../services/playerApi";
import { useRangeDrag } from "./useRangeDrag";

const format = (seconds: number) => {
  const total = Math.max(0, Math.floor(seconds));
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
};

const TICK_MS = 500;
// A seek is confirmed once the reported position is near the target.
const seekSettled = (live: number, target: number) => Math.abs(live - target) <= 2;

// Music Assistant reports the position only on track changes and seeks, so it advances here while playing.
function useLivePosition(track: MaState["track"], playing: boolean) {
  const [anchor, setAnchor] = useState(() => ({ track, at: performance.now() }));
  const [now, setNow] = useState(anchor.at);
  if (anchor.track !== track) setAnchor({ track, at: performance.now() });
  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => setNow(performance.now()), TICK_MS);
    return () => clearInterval(timer);
  }, [playing]);
  if (!track) return 0;
  const elapsed = playing ? Math.max(0, now - anchor.at) / 1000 : 0;
  const position = track.position_seconds + elapsed;
  return track.duration && track.duration > 0 ? Math.min(position, track.duration) : position;
}

interface Props {
  state: MaState | null;
  canSeek: boolean;
  disabled: boolean;
  onSeek: (position: number) => Promise<boolean> | null;
}

export function NowPlaying({ state, canSeek, disabled, onSeek }: Props) {
  const text = useMessages();
  const status = state?.connection.status ?? "connecting";
  const track = state?.track;
  const duration = track?.duration;
  const title = track?.title || text.unknownTitle;
  const live = useLivePosition(track ?? null, !disabled && state?.player?.state === "playing");
  const seek = useRangeDrag(onSeek, { commitOnRelease: true, live, settled: seekSettled });
  const position = (canSeek && !disabled ? seek.preview : null) ?? live;
  return <>
    <section aria-label={text.nowPlaying} className="now-playing">
      {status !== "connected" && <p role="status">{text[status]}</p>}
      {status === "connected" && (track
        ? <>
          <h1 className={title.length > 5 ? "track-title long" : "track-title"}>{title}</h1>
          <p className="track-artist">{track.artist || text.unknownArtist}</p>
        </>
        : <p>{text.nothingPlaying}</p>)}
    </section>
    {track && duration != null && duration > 0 && <section aria-label={text.trackProgress} className="progress">
      {canSeek
        ? <input type="range" aria-label={text.seek} min={0} max={duration} step={1} disabled={disabled}
          style={{ "--percent": `${100 * Math.min(1, Math.max(0, position / duration))}%` } as CSSProperties}
          value={Math.floor(Math.min(position, duration))} {...seek.events} />
        : <progress aria-label={text.playbackPosition} max={duration} value={position} />}
      <div className="times">
        <span>{format(position)}</span>
        <span>{format(duration)}</span>
      </div>
    </section>}
  </>;
}
