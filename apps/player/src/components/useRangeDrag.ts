import { useEffect, useRef, useState } from "react";
import type { ChangeEvent, PointerEvent } from "react";

export function useRangeDrag(onChange: (value: number) => Promise<void>, commitOnRelease = false) {
  const active = useRef<{ value: number | null; listeners: AbortController } | null>(null);
  const [preview, setPreview] = useState<number | null>(null);
  const [pending, setPending] = useState<{ value: number } | null>(null);
  useEffect(() => () => active.current?.listeners.abort(), []);

  function apply(value: number) {
    const change = { value };
    setPending(change);
    void onChange(value).finally(() => setPending(current => current === change ? null : current));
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
