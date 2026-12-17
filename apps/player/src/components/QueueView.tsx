import { can } from "../services/playerApi";
import type { Privilege, QueueItem } from "../services/playerApi";

interface Props {
  privileges: Privilege[];
  queue: QueueItem[];
  disabled: boolean;
  onAction: (action: string, params?: Record<string, unknown>) => void;
}

export function QueueView({ privileges, queue, disabled, onAction }: Props) {
  const ops = can(privileges, "queue_operations");
  const start = can(privileges, "forward");
  return <section aria-label="Queue" className="scroll-section">
    <h2>Queue</h2>
    {queue.length === 0 ? <p>Queue is empty.</p> : <ol className="results">{queue.map(item => <li key={item.queue_item_id}>
      <span className="item-text">{item.title} {item.artist ?? ""}</span>
      {start && <button disabled={disabled} onClick={() => onAction("play_item", { queue_item_id: item.queue_item_id })}>Play</button>}
      {ops && <>
        <button disabled={disabled} onClick={() => onAction("move_item", { queue_item_id: item.queue_item_id, new_position: Math.max(item.position - 1, 0) })}>Up</button>
        <button disabled={disabled} onClick={() => onAction("move_item", { queue_item_id: item.queue_item_id, new_position: item.position + 1 })}>Down</button>
        <button disabled={disabled} onClick={() => onAction("remove_item", { queue_item_id: item.queue_item_id })}>Remove</button></>}</li>)}</ol>}
    {ops && <button disabled={disabled} onClick={() => onAction("clear_queue")}>Clear queue</button>}
  </section>;
}
