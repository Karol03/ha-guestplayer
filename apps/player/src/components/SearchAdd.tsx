import { useState } from "react";
import { searchMusic } from "../services/playerApi";
import type { SearchItem } from "../services/playerApi";

interface Props {
  canAdd: boolean;
  disabled: boolean;
  onAction: (action: string, params?: Record<string, unknown>) => void;
}

export function SearchAdd({ canAdd, disabled, onAction }: Props) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchItem[]>([]);
  const [error, setError] = useState("");
  const search = () => searchMusic(query)
    .then(found => { setError(""); setResults([...found.tracks, ...found.albums, ...found.playlists]); })
    .catch(() => { setResults([]); setError("Search failed. Please try again."); });
  return <section aria-label={canAdd ? "Add to queue" : "Search music"} className="scroll-section">
    {error && <p role="alert">{error}</p>}
    <form className="search-row" onSubmit={event => { event.preventDefault(); void search(); }}>
      <input aria-label={canAdd ? "Find music to queue" : "Find music"} value={query} onChange={event => setQuery(event.target.value)} placeholder={canAdd ? "Search to add" : "Search music"} />
      <button type="submit" disabled={disabled}>Search</button>
    </form>
    <ul className="results">{results.map(item => <li key={item.uri}>
      <span className="item-text">{item.title} {item.artist ?? ""}</span>
      {canAdd && <>
        <button disabled={disabled} onClick={() => onAction("add_to_queue", { uri: item.uri, mode: "end" })}>Add</button>
        <button disabled={disabled} onClick={() => onAction("add_to_queue", { uri: item.uri, mode: "next" })}>Play next</button>
      </>}</li>)}</ul>
  </section>;
}
