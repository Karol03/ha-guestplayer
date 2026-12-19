import { useLayoutEffect, useRef, useState } from "react";
import type { KeyboardEvent, PointerEvent } from "react";
import { UserMark } from "@guestplayer/shared";
import { useMessages } from "../localization/LocaleProvider";
import { can } from "../services/playerApi";
import type { Privilege, QueueItem } from "../services/playerApi";
import { PlayerIcon } from "./PlayerIcon";
import { SongList } from "./SongList";

interface Props {
  privileges: Privilege[];
  queue: QueueItem[];
  disabled: boolean;
  onAction: (action: string, params?: Record<string, unknown>) => void;
}

type Gesture = {
  id: string;
  pointer: number;
  x: number;
  y: number;
  active: boolean;
} & (
  | { kind: "swipe"; width: number }
  | { kind: "drag"; order: string[]; list: HTMLElement; target: number; frame: number; clientY: number }
);

type Preview = { id: string } & (
  | { kind: "swipe"; offset: number; armed: boolean }
  | { kind: "drag"; target: number }
);

const GESTURE_SLOP = 10;

export function QueueView({ privileges, queue, disabled, onAction }: Props) {
  const text = useMessages();
  const edit = can(privileges, "queue_edit");
  const clear = can(privileges, "queue_clear");
  const gesture = useRef<Gesture | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);

  function reset() {
    const current = gesture.current;
    if (current?.kind === "drag") cancelAnimationFrame(current.frame);
    gesture.current = null;
    setPreview(null);
  }

  function isAvailable(current: Gesture) {
    return !disabled && (current.kind === "swipe"
      ? clear && queue.some(item => item.queue_item_id === current.id)
      : edit && current.order.length === queue.length
        && queue.every((item, index) => item.queue_item_id === current.order[index]));
  }

  useLayoutEffect(() => {
    if (gesture.current && !isAvailable(gesture.current)) reset();
  });

  useLayoutEffect(() => () => {
    if (gesture.current?.kind === "drag") cancelAnimationFrame(gesture.current.frame);
  }, []);

  function start(event: PointerEvent<HTMLLIElement>, id: string) {
    if (disabled || gesture.current || !event.isPrimary || event.button !== 0) return;
    const drag = (event.target as Element).closest(".queue-grip");
    const base = { id, pointer: event.pointerId, x: event.clientX, y: event.clientY, active: false };
    if (drag && edit) {
      gesture.current = {
        ...base, kind: "drag", order: queue.map(item => item.queue_item_id),
        list: event.currentTarget.parentElement!, target: queue.findIndex(item => item.queue_item_id === id),
        frame: 0, clientY: event.clientY,
      };
    } else if (!drag && clear) {
      gesture.current = { ...base, kind: "swipe", width: event.currentTarget.getBoundingClientRect().width };
    } else {
      return;
    }
    // The section stays mounted and in place while the dragged row changes position.
    event.currentTarget.closest("section")?.setPointerCapture(event.pointerId);
  }

  function updateDrag(current: Extract<Gesture, { kind: "drag" }>) {
    const target = Array.from(current.list.children).filter(row => {
      if (row.getAttribute("data-queue-id") === current.id) return false;
      const { top, height } = row.getBoundingClientRect();
      return current.clientY > top + height / 2;
    }).length;
    current.target = target;
    setPreview(previous => previous?.kind === "drag" && previous.target === target
      ? previous : { kind: "drag", id: current.id, target });
  }

  function trackScroll(current: Extract<Gesture, { kind: "drag" }>) {
    current.frame = 0;
    const { top, bottom } = current.list.getBoundingClientRect();
    const edge = Math.min(32, (bottom - top) / 4);
    const step = current.clientY < top + edge ? -8 : current.clientY > bottom - edge ? 8 : 0;
    if (!step) return;
    const before = current.list.scrollTop;
    current.list.scrollTop += step;
    if (current.list.scrollTop === before) return;
    updateDrag(current);
    current.frame = requestAnimationFrame(() => trackScroll(current));
  }

  function move(event: PointerEvent<HTMLElement>) {
    const current = gesture.current;
    if (!current || current.pointer !== event.pointerId) return;
    const dx = event.clientX - current.x;
    const dy = event.clientY - current.y;
    if (!current.active) {
      if (current.kind === "drag" ? Math.abs(dy) < GESTURE_SLOP : Math.max(Math.abs(dx), Math.abs(dy)) < GESTURE_SLOP) return;
      if (current.kind === "swipe" && Math.abs(dx) < 1.4 * Math.abs(dy)) {
        reset();
        return;
      }
      current.active = true;
    }
    if (current.kind === "swipe") {
      const offset = Math.max(-current.width, Math.min(dx, current.width));
      setPreview({ id: current.id, kind: "swipe", offset, armed: Math.abs(dx) >= current.width * .3 });
    } else {
      current.clientY = event.clientY;
      updateDrag(current);
      if (!current.frame && current.list.scrollHeight > current.list.clientHeight) {
        current.frame = requestAnimationFrame(() => trackScroll(current));
      }
    }
  }

  const removeItem = (id: string) => onAction("remove_item", { queue_item_id: id });
  const moveItem = (id: string, from: number, to: number) => {
    if (to !== from && to >= 0 && to < queue.length) onAction("move_item", { queue_item_id: id, new_position: to });
  };

  function finish(event: PointerEvent<HTMLElement>) {
    const current = gesture.current;
    if (!current || current.pointer !== event.pointerId) return;
    reset();
    if (!current.active || !isAvailable(current)) return;
    if (current.kind === "drag") moveItem(current.id, current.order.indexOf(current.id), current.target);
    else if (Math.abs(event.clientX - current.x) >= current.width * .3) removeItem(current.id);
  }

  function cancel(event: PointerEvent<HTMLElement>) {
    if (gesture.current?.pointer === event.pointerId) reset();
  }

  function keyDown(event: KeyboardEvent<HTMLLIElement>, id: string) {
    if (disabled) return;
    if (event.key === "Delete" && clear) {
      event.preventDefault();
      removeItem(id);
    } else if (edit && (event.key === "ArrowUp" || event.key === "ArrowDown")) {
      event.preventDefault();
      const from = queue.findIndex(item => item.queue_item_id === id);
      moveItem(id, from, from + (event.key === "ArrowUp" ? -1 : 1));
    }
  }

  const rows = [...queue];
  if (preview?.kind === "drag" && gesture.current && isAvailable(gesture.current)) {
    const from = rows.findIndex(item => item.queue_item_id === preview.id);
    rows.splice(preview.target, 0, rows.splice(from, 1)[0]);
  }

  return <section aria-label={text.queue} className="queue" onPointerMove={move} onPointerUp={finish}
    onPointerCancel={cancel} onLostPointerCapture={cancel}>
    <h2>{text.queue} <small aria-hidden="true">{String(queue.length).padStart(2, "0")}</small></h2>
    {rows.length === 0 ? <>
      <p className="notice">{text.queueEmpty}</p>
      {!disabled && (clear || edit) && <p className="queue-hint">
        {clear && text.swipeToRemove}{clear && edit && " "}{edit && text.dragToReorder}
      </p>}
    </> :
      <SongList>{rows.map((item, index) => {
        const title = item.title || text.unknownTitle;
        const active = preview?.id === item.queue_item_id ? preview : null;
        const swiping = active?.kind === "swipe";
        return <li key={item.queue_item_id} data-queue-id={item.queue_item_id}
          className={`song numbered${!disabled && clear ? " swipeable" : ""}${swiping ? active.armed ? " swiping armed" : " swiping" : active ? " moving" : ""}`}
          style={swiping ? { transform: `translateX(${active.offset}px)` } : undefined}
          tabIndex={!disabled && clear && !edit ? 0 : undefined}
          aria-keyshortcuts={!disabled && clear && !edit ? "Delete" : undefined}
          onPointerDown={event => start(event, item.queue_item_id)}
          onKeyDown={event => keyDown(event, item.queue_item_id)}>
          <small aria-hidden="true">{String(index + 1).padStart(2, "0")}</small>
          <div className="song-text"><b>{title}</b>{item.artist && <span>{item.artist}</span>}</div>
          <UserMark marker={item.marker} />
          {edit && <button type="button" className="queue-grip" disabled={disabled} aria-label={text.reorder(title)}
            aria-keyshortcuts={clear ? "ArrowUp ArrowDown Delete" : "ArrowUp ArrowDown"}><PlayerIcon name="grip" /></button>}
        </li>;
      })}</SongList>}
    {clear && <button className="clear-queue" disabled={disabled} onClick={() => onAction("clear_queue")}>{text.clearQueue}</button>}
  </section>;
}
