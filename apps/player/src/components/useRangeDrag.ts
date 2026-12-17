import { useEffect, useRef, useState } from "react";
import type { ChangeEvent, PointerEvent } from "react";

// How long a sent value is shown at most while waiting for the player to confirm it.
export const HOLD_MS = 4000;

interface Options {
  // Send the value only when the pointer is released, not on every step of a drag.
  commitOnRelease?: boolean;
  // The value the player currently reports.
  live?: number | null;
  // Whether the reported value confirms the sent target (baseline: what was reported when it was sent).
  settled?: (live: number, target: number, baseline: number | null) => boolean;
}

interface Pending { value: number; baseline: number | null }

/**
 * A range input that previews the dragged value and, once sent, keeps showing it until the
 * player reports it: Music Assistant echoes the old value for a moment before the new one.
 * onChange returns null when the value was not sent (for example during the action cooldown),
 * otherwise a promise that resolves false when the action failed.
 */
export function useRangeDrag(onChange: (value: number) => Promise<boolean> | null, options: Options = {}) {
  const { commitOnRelease = false, live = null, settled = (now, target) => now === target } = options;
  const active = useRef<{ value: number | null; listeners: AbortController } | null>(null);
  const [preview, setPreview] = useState<number | null>(null);
  const [pending, setPending] = useState<Pending | null>(null);
  useEffect(() => () => active.current?.listeners.abort(), []);

  const release = (change: Pending) => setPending(current => current === change ? null : current);
  useEffect(() => {
    if (pending && live != null && settled(live, pending.value, pending.baseline)) release(pending);
  });
  useEffect(() => {
    if (!pending) return;
    const timer = setTimeout(() => release(pending), HOLD_MS);
    return () => clearTimeout(timer);
  }, [pending]);

  function apply(value: number) {
    const sent = onChange(value);
    if (!sent) return;
    const change = { value, baseline: live };
    setPending(change);
    void sent.then(ok => { if (!ok) release(change); }, () => release(change));
  }

  function finish(commit = false) {
    const drag = active.current;
    if (!drag) return;
    active.current = null;
    drag.listeners.abort();
    setPreview(null);
    if (commit && commitOnRelease && drag.value != null) apply(drag.value);
  }

  return {
    preview: preview ?? pending?.value,
    events: {
      onPointerDown(event: PointerEvent<HTMLInputElement>) {
        if (event.button > 0 || active.current) return;
        const { currentTarget, pointerId } = event;
        const listeners = new AbortController();
        active.current = { value: null, listeners };
        // Observe releases outside the input without taking capture from the native range control.
        window.addEventListener("pointerup", released => {
          if (released.pointerId === pointerId) finish(!currentTarget.disabled);
        }, { signal: listeners.signal });
        window.addEventListener("pointercancel", canceled => {
          if (canceled.pointerId === pointerId) finish();
        }, { signal: listeners.signal });
      },
      onChange(event: ChangeEvent<HTMLInputElement>) {
        const value = Number(event.target.value);
        if (active.current) {
          active.current.value = value;
          setPreview(value);
          if (commitOnRelease) return;
        }
        apply(value);
      },
      onBlur: () => finish(),
    },
  };
}
