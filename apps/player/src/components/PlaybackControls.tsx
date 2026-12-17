import { useRef, useState } from "react";
import type { CSSProperties } from "react";
import { can } from "../services/playerApi";
import type { MaState, Privilege } from "../services/playerApi";
import { PlayerIcon } from "./PlayerIcon";

interface Props {
  privileges: Privilege[];
  player: MaState["player"];
  disabled: boolean;
  onAction: (action: string, params?: Record<string, unknown>) => void;
}

const DEBOUNCE_MS = 400;

export function PlaybackControls({ privileges, player, disabled, onAction }: Props) {
  const lastSkip = useRef(0);
  const [dragVolume, setDragVolume] = useState<number | null>(null);
  const skip = (action: "previous" | "next") => {
    const now = Date.now();
    if (now - lastSkip.current < DEBOUNCE_MS) return;
    lastSkip.current = now;
    onAction(action);
  };
  const navigation = can(privileges, "track_navigation");
  const playback = can(privileges, "playback_control");
  const canAdjustVolume = can(privileges, "volume");
  const playing = player?.state === "playing";
  const volume = dragVolume ?? player?.volume;
  const sliderVolume = Math.min(70, Math.max(1, volume ?? 1));
  const hasTransport = navigation || playback;
  if (!hasTransport && !canAdjustVolume) return null;

  return <div role={hasTransport ? "group" : undefined} aria-label={hasTransport ? "Playback controls" : undefined}>
    {hasTransport && <div className="transport">
      {navigation && <button className="previous" aria-label="Previous" disabled={disabled} onClick={() => skip("previous")}><PlayerIcon name="previous" /></button>}
      {playback && <button className="primary" aria-label={playing ? "Pause" : "Play"} disabled={disabled}
        onClick={() => onAction(playing ? "pause" : "play")}><PlayerIcon name={playing ? "pause" : "play"} /></button>}
      {navigation && <button className="next" aria-label="Next" disabled={disabled} onClick={() => skip("next")}><PlayerIcon name="next" /></button>}
    </div>}
    {(playback || canAdjustVolume) && <div className="volume">
      {playback
        ? <button aria-label={player?.muted ? "Unmute" : "Mute"} disabled={disabled}
          onClick={() => onAction("mute", { muted: !player?.muted })}><PlayerIcon name="volume" muted={player?.muted} /></button>
        : <PlayerIcon name="volume" muted={player?.muted} />}
      {canAdjustVolume && <label className="volume-slider">
        <input aria-label="Player volume" aria-valuetext={volume == null ? "Volume unavailable" : `${volume}%`}
          type="range" min="1" max="70" step="1" disabled={disabled || volume == null}
          style={{ "--percent": `${100 * (sliderVolume - 1) / 69}%` } as CSSProperties}
          value={sliderVolume}
          onChange={event => { const volume = Number(event.target.value); setDragVolume(volume); onAction("set_volume", { volume }); }}
          onPointerUp={() => setDragVolume(null)} onBlur={() => setDragVolume(null)} />
        <span>{volume == null ? "-" : `${volume}%`}</span>
      </label>}
      {playback && player?.state !== "idle" &&
        <button className="stop" aria-label="Stop" disabled={disabled} onClick={() => onAction("stop")}><PlayerIcon name="stop" /></button>}
    </div>}
  </div>;
}
