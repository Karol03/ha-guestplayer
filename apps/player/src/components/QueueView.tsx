import { can } from "../services/playerApi";
import type { Privilege, QueueItem } from "../services/playerApi";

interface Props {
  privileges: Privilege[];
  queue: QueueItem[];
  disabled: boolean;
  onAction: (action: string, params?: Record<string, unknown>) => void;
}

export function QueueView({ privileges, queue, disabled, onAction }: Props) {
  const edit = can(privileges, "queue_edit");
  const clear = can(privileges, "queue_clear");
  return <section aria-label="Queue" className="scroll-section">
    <h2>Queue</h2>
    {queue.length === 0 ? <p>Queue is empty.</p> : <ol className="results">{queue.map(item => <li key={item.queue_item_id}>
      <span className="item-text">{item.title} {item.artist ?? ""}</span>
      {edit && <>
        <button disabled={disabled} onClick={() => onAction("move_item", { queue_item_id: item.queue_item_id, new_position: Math.max(item.position - 1, 0) })}>Up</button>
        <button disabled={disabled} onClick={() => onAction("move_item", { queue_item_id: item.queue_item_id, new_position: item.position + 1 })}>Down</button>
      </>}
      {clear && <button disabled={disabled} onClick={() => onAction("remove_item", { queue_item_id: item.queue_item_id })}>Remove</button>}</li>)}</ol>}
    {clear && <button disabled={disabled} onClick={() => onAction("clear_queue")}>Clear queue</button>}
  </section>;
}
