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

export function QueueView({ privileges, queue, disabled, onAction }: Props) {
  const edit = can(privileges, "queue_edit");
  const clear = can(privileges, "queue_clear");
  return <section aria-label="Queue" className="queue">
    <h2>Queue <small aria-hidden="true">{String(queue.length).padStart(2, "0")}</small></h2>
    {queue.length === 0 ? <p className="notice">Queue is empty.</p> : <SongList>{queue.map((item, index) => <li className="song numbered" key={item.queue_item_id}>
      <small aria-hidden="true">{String(index + 1).padStart(2, "0")}</small>
      <div className="song-text"><b>{item.title || "Unknown title"}</b>{item.artist && <span>{item.artist}</span>}</div>
      {(edit || clear) && <div className="song-actions">
        {edit && <>
          <button aria-label="Up" disabled={disabled} onClick={() => onAction("move_item", { queue_item_id: item.queue_item_id, new_position: Math.max(item.position - 1, 0) })}><PlayerIcon name="up" /></button>
          <button aria-label="Down" disabled={disabled} onClick={() => onAction("move_item", { queue_item_id: item.queue_item_id, new_position: item.position + 1 })}><PlayerIcon name="down" /></button>
        </>}
        {clear && <button aria-label="Remove" disabled={disabled} onClick={() => onAction("remove_item", { queue_item_id: item.queue_item_id })}><PlayerIcon name="remove" /></button>}
      </div>}
    </li>)}</SongList>}
    {clear && <button className="clear-queue" disabled={disabled} onClick={() => onAction("clear_queue")}>Clear queue</button>}
  </section>;
}
