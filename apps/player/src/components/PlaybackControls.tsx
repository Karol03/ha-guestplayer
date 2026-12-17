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
  const controls = can(privileges, "forward") || can(privileges, "stop");
  return <>
    {controls && <div aria-label="Playback controls" role="group" className="controls">
      {can(privileges, "forward") && <button disabled={disabled} onClick={() => skip("previous")}>Previous</button>}
      {can(privileges, "stop") && (player?.state === "playing"
        ? <>
          <button disabled={disabled} onClick={() => onAction("pause")}>Pause</button>
          <button disabled={disabled} onClick={() => onAction("stop")}>Stop</button>
        </>
        : <button disabled={disabled} onClick={() => onAction("play")}>Play</button>)}
      {can(privileges, "forward") && <button disabled={disabled} onClick={() => skip("next")}>Next</button>}
    </div>}
    {can(privileges, "volume") && <label className="volume">
      <span>Volume {dragVolume ?? player?.volume ?? 0}%</span>
      <input aria-label="Player volume" type="range" min="0" max="100" step="5" disabled={disabled}
        value={dragVolume ?? player?.volume ?? 0}
        onChange={event => { const volume = Number(event.target.value); setDragVolume(volume); onAction("set_volume", { volume }); }}
        onPointerUp={() => setDragVolume(null)} onBlur={() => setDragVolume(null)} />
    </label>}
  </>;
}
