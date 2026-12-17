import { useState } from "react";
import { searchMusic } from "../services/playerApi";
import type { SearchItem } from "../services/playerApi";

interface Props {
  disabled: boolean;
  onAction: (action: string, params?: Record<string, unknown>) => void;
}

export function SearchAdd({ disabled, onAction }: Props) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchItem[]>([]);
  const [error, setError] = useState("");
  const search = () => searchMusic(query)
    .then(found => { setError(""); setResults([...found.tracks, ...found.albums, ...found.playlists]); })
    .catch(() => { setResults([]); setError("Search failed. Please try again."); });
  return <section aria-label="Add to queue" className="scroll-section">
    {error && <p role="alert">{error}</p>}
    <form className="search-row" onSubmit={event => { event.preventDefault(); void search(); }}>
      <input aria-label="Find music to queue" value={query} onChange={event => setQuery(event.target.value)} placeholder="Search to add" />
      <button type="submit" disabled={disabled}>Search</button>
    </form>
    <ul className="results">{results.map(item => <li key={item.uri}>
      <span className="item-text">{item.title} {item.artist ?? ""}</span>
      <button disabled={disabled} onClick={() => onAction("add_to_queue", { uri: item.uri, mode: "end" })}>Add</button>
      <button disabled={disabled} onClick={() => onAction("add_to_queue", { uri: item.uri, mode: "next" })}>Play next</button></li>)}</ul>
  </section>;
}
