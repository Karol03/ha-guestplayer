import { useRef, useState } from "react";
import { can } from "../services/playerApi";
import type { MaState, Privilege } from "../services/playerApi";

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
  const volume = dragVolume ?? player?.volume ?? 1;
  return <>
    {(navigation || playback) && <div aria-label="Playback controls" role="group" className="controls">
      {navigation && <button disabled={disabled} onClick={() => skip("previous")}>Previous</button>}
      {playback && <>
        {player?.state === "playing"
          ? <button disabled={disabled} onClick={() => onAction("pause")}>Pause</button>
          : <button disabled={disabled} onClick={() => onAction("play")}>Play</button>}
        {player?.state !== "idle" && <button disabled={disabled} onClick={() => onAction("stop")}>Stop</button>}
        <button disabled={disabled} onClick={() => onAction("mute", { muted: !player?.muted })}>{player?.muted ? "Unmute" : "Mute"}</button>
      </>}
      {navigation && <button disabled={disabled} onClick={() => skip("next")}>Next</button>}
    </div>}
    {can(privileges, "volume") && <label className="volume">
      <span>Volume {volume}%</span>
      <input aria-label="Player volume" type="range" min="1" max="70" step="1" disabled={disabled}
        value={Math.min(70, Math.max(1, volume))}
        onChange={event => { const volume = Number(event.target.value); setDragVolume(volume); onAction("set_volume", { volume }); }}
        onPointerUp={() => setDragVolume(null)} onBlur={() => setDragVolume(null)} />
    </label>}
  </>;
}
