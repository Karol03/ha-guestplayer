import type { CSSProperties } from "react";
import { useMessages } from "../localization/LocaleProvider";
import { can } from "../services/playerApi";
import type { MaState, Privilege } from "../services/playerApi";
import { PlayerIcon } from "./PlayerIcon";
import { useRangeDrag } from "./useRangeDrag";

interface Props {
  privileges: Privilege[];
  player: MaState["player"];
  disabled: boolean;
  onAction: (action: string, params?: Record<string, unknown>) => Promise<boolean> | null;
}

// The level a device reports can differ by a step from the one sent; any other change is someone else's.
const volumeSettled = (live: number, target: number, baseline: number | null) =>
  Math.abs(live - target) <= 1 || live !== baseline;

export function PlaybackControls({ privileges, player, disabled, onAction }: Props) {
  const text = useMessages();
  const volumeControl = useRangeDrag(volume => onAction("set_volume", { volume }),
    { commitOnRelease: true, live: player?.volume ?? null, settled: volumeSettled });
  const navigation = can(privileges, "track_navigation");
  const playback = can(privileges, "playback_control");
  const canAdjustVolume = can(privileges, "volume");
  const playing = player?.state === "playing";
  const volume = (disabled ? null : volumeControl.preview) ?? player?.volume;
  const sliderVolume = Math.min(70, Math.max(1, volume ?? 1));
  const hasTransport = navigation || playback;
  if (!hasTransport && !canAdjustVolume) return null;

  return <div role={hasTransport ? "group" : undefined} aria-label={hasTransport ? text.playbackControls : undefined}>
    {hasTransport && <div className="transport">
      {navigation && <button className="previous" aria-label={text.previous} disabled={disabled} onClick={() => onAction("previous")}><PlayerIcon name="previous" /></button>}
      {playback && <button className="primary" aria-label={playing ? text.pause : text.play} disabled={disabled}
        onClick={() => onAction(playing ? "pause" : "play")}><PlayerIcon name={playing ? "pause" : "play"} /></button>}
      {navigation && <button className="next" aria-label={text.next} disabled={disabled} onClick={() => onAction("next")}><PlayerIcon name="next" /></button>}
    </div>}
    {(playback || canAdjustVolume) && <div className="volume">
      {playback
        ? <button aria-label={player?.muted ? text.unmute : text.mute} disabled={disabled}
          onClick={() => onAction("mute", { muted: !player?.muted })}><PlayerIcon name="volume" muted={player?.muted} /></button>
        : <PlayerIcon name="volume" muted={player?.muted} />}
      {canAdjustVolume && <label className="volume-slider">
        <input aria-label={text.volume} aria-valuetext={volume == null ? text.volumeUnavailable : `${volume}%`}
          type="range" min="1" max="70" step="1" disabled={disabled || volume == null}
          style={{ "--percent": `${100 * (sliderVolume - 1) / 69}%` } as CSSProperties}
          value={sliderVolume} {...volumeControl.events} />
        <span>{volume == null ? "-" : `${volume}%`}</span>
      </label>}
      {playback && player?.state !== "idle" &&
        <button className="stop" aria-label={text.stop} disabled={disabled} onClick={() => onAction("stop")}><PlayerIcon name="stop" /></button>}
    </div>}
  </div>;
}
