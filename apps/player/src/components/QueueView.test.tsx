import { fireEvent, render, screen } from "@testing-library/react";
import type { Privilege } from "../services/playerApi";
import { QueueView } from "./QueueView";

const queue = ["One", "Two", "Three"].map((title, position) => ({
  queue_item_id: title, title, position, artist: null,
}));

const swipeHint = /Swipe left or right to remove\./;
const dragHint = /Drag the handle to reorder\./;

test("keeps a mark with its queue item when rows reorder", () => {
  const marked = { ...queue[0], artist: "Performer", marker: { color_id: 0, mark_id: 18 } };
  const props = { privileges: ["queue_edit"] as Privilege[], disabled: false, onAction: vi.fn() };
  const { rerender } = render(<QueueView {...props} queue={[marked, queue[1]]} />);
  const mark = screen.getAllByRole("listitem")[0].querySelector(".user-mark");
  expect(mark?.querySelector("path")).toHaveAttribute("d", "M9 29 L10 29 M29 19 L30 19 M49 9 L50 9");
  expect(mark?.querySelector("path")).toHaveAttribute("stroke-width", "8");
  expect(screen.getByText("One").tagName).toBe("B");
  expect(screen.getByText("Performer").tagName).toBe("SPAN");
  rerender(<QueueView {...props} queue={[queue[1], marked]} />);
  const [unmarkedRow, markedRow] = screen.getAllByRole("listitem");
  expect(unmarkedRow.querySelector(".user-mark")).toBeNull();
  expect(markedRow.querySelector(".user-mark")).toBe(mark);
});

test("shows gesture hints only while the queue is empty", () => {
  const props = { privileges: ["queue_edit", "queue_clear"], onAction: vi.fn(), disabled: false };
  const { rerender } = render(<QueueView {...props} queue={[]} />);
  expect(screen.getByText(swipeHint)).toBeVisible();
  expect(screen.getByText(dragHint)).toBeVisible();

  rerender(<QueueView {...props} queue={queue.slice(0, 1)} />);
  expect(screen.queryByText(swipeHint)).not.toBeInTheDocument();
  expect(screen.queryByText(dragHint)).not.toBeInTheDocument();

  rerender(<QueueView {...props} queue={[]} />);
  expect(screen.getByText(swipeHint)).toBeVisible();
  expect(screen.getByText(dragHint)).toBeVisible();
});

test.each([
  { privileges: ["queue_clear"], disabled: false, swipe: true, drag: false },
  { privileges: ["queue_edit"], disabled: false, swipe: false, drag: true },
  { privileges: [], disabled: false, swipe: false, drag: false },
  { privileges: ["queue_clear", "queue_edit"], disabled: true, swipe: false, drag: false },
])("respects gesture permissions in an empty queue ($privileges, disabled=$disabled)", ({ privileges, disabled, swipe, drag }) => {
  render(<QueueView privileges={privileges} disabled={disabled} queue={[]} onAction={vi.fn()} />);
  if (swipe) expect(screen.getByText(swipeHint)).toBeVisible();
  else expect(screen.queryByText(swipeHint)).not.toBeInTheDocument();
  if (drag) expect(screen.getByText(dragHint)).toBeVisible();
  else expect(screen.queryByText(dragHint)).not.toBeInTheDocument();
});

function setup() {
  const onAction = vi.fn();
  const props = { privileges: ["queue_edit", "queue_clear"], queue, onAction, disabled: false };
  const view = render(<QueueView {...props} />);
  const section = screen.getByRole("region", { name: "Queue" });
  Object.defineProperty(section, "setPointerCapture", { value: vi.fn() });
  const rows = screen.getAllByRole("listitem");
  rows.forEach(row => vi.spyOn(row, "getBoundingClientRect").mockImplementation(() => {
    const index = screen.getAllByRole("listitem").indexOf(row);
    return new DOMRect(0, index * 50, 300, 50);
  }));
  return { onAction, rows, section, props, ...view };
}

function pointer(target: Element, type: string, clientX: number, clientY: number) {
  const event = new MouseEvent(type, { bubbles: true, clientX, clientY });
  Object.defineProperties(event, { pointerId: { value: 1 }, isPrimary: { value: true } });
  fireEvent(target, event);
}

test.each([-1, 1])("removes a row on a committed swipe in direction %s", direction => {
  const { rows, section, onAction } = setup();
  pointer(rows[0], "pointerdown", 150, 25);
  pointer(section, "pointermove", 150 + direction * 100, 25);
  expect(rows[0]).toHaveClass("armed");
  expect(onAction).not.toHaveBeenCalled();
  pointer(section, "pointerup", 150 + direction * 100, 25);
  expect(onAction.mock.calls).toEqual([["remove_item", { queue_item_id: "One" }]]);
});

test.each([
  [190, 25, "pointerup"],
  [170, 125, "pointerup"],
  [260, 25, "pointercancel"],
])("does not remove on a short, vertical or canceled swipe (%s %s %s)", (x, y, end) => {
  const { rows, section, onAction } = setup();
  pointer(rows[0], "pointerdown", 150, 25);
  pointer(section, "pointermove", x, y);
  pointer(section, end, x, y);
  expect(rows[0]).not.toHaveClass("swiping");
  expect(onAction).not.toHaveBeenCalled();
});

test("previews a multi-row drag and moves only on drop", () => {
  const { rows, section, onAction } = setup();
  pointer(screen.getByRole("button", { name: "Reorder One" }), "pointerdown", 265, 25);
  pointer(section, "pointermove", 265, 135);
  expect(screen.getAllByRole("listitem")).toEqual([rows[1], rows[2], rows[0]]);
  expect(onAction).not.toHaveBeenCalled();
  pointer(section, "pointerup", 265, 135);
  expect(onAction.mock.calls).toEqual([["move_item", { queue_item_id: "One", new_position: 2 }]]);
});

test("discards a drag if the queue changes before drop", () => {
  const { rows, section, onAction, rerender, props } = setup();
  pointer(screen.getByRole("button", { name: "Reorder Three" }), "pointerdown", 265, 125);
  pointer(section, "pointermove", 265, 15);
  expect(screen.getAllByRole("listitem")[0]).toBe(rows[2]);
  rerender(<QueueView {...props} queue={queue.slice(1)} />);
  pointer(section, "pointerup", 265, 15);
  expect(screen.getAllByRole("listitem")).toEqual(rows.slice(1));
  expect(onAction).not.toHaveBeenCalled();
});
