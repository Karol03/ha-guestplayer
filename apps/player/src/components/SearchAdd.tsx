import { useEffect, useRef, useState } from "react";
import { searchMusic } from "../services/playerApi";
import type { SearchItem } from "../services/playerApi";
import { PlayerIcon } from "./PlayerIcon";
import { SongList } from "./SongList";

interface Props {
  canAdd: boolean;
  disabled: boolean;
  onAction: (action: string, params?: Record<string, unknown>) => void;
}

export function SearchAdd({ canAdd, disabled, onAction }: Props) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchItem[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const submitSearch = useRef<(() => void) | null>(null);

  useEffect(() => {
    const term = query.trim();
    if (!term || disabled) {
      setLoading(false);
      return;
    }

    let active = true;
    let pending = false;
    const runSearch = () => {
      if (pending) return;
      clearTimeout(timer);
      pending = true;
      setLoading(true);
      setResults([]);
      setError("");
      void searchMusic(term).then(found => {
        if (!active) return;
        setResults([...found.tracks, ...found.albums, ...found.playlists]);
      }).catch(() => {
        if (!active) return;
        setError("Search failed. Please try again.");
      }).finally(() => {
        pending = false;
        if (active) setLoading(false);
      });
    };
    const timer = setTimeout(runSearch, 2000);
    submitSearch.current = runSearch;
    return () => {
      active = false;
      clearTimeout(timer);
      submitSearch.current = null;
    };
  }, [query, disabled]);

  return <section aria-label={canAdd ? "Add to queue" : "Search music"}>
    <form role="search" className="search-row" onSubmit={event => {
      event.preventDefault();
      submitSearch.current?.();
    }}>
      <input type="search" enterKeyHint="search" aria-label={canAdd ? "Find music to queue" : "Find music"} value={query} onChange={event => {
        setQuery(event.target.value);
        setResults([]);
        setError("");
        setLoading(false);
      }} placeholder="Title or artist" />
    </form>
    {error && <p role="alert" className="notice">{error}</p>}
    {loading && <p role="status" className="search-loading">Searching...</p>}
    {results.length > 0 && <SongList label="Search results">{results.map(item => <li className="song" key={item.uri}>
      <div className="song-text"><b>{item.title || "Unknown title"}</b>{item.artist && <span>{item.artist}</span>}</div>
      {canAdd && <div className="song-actions">
        <button className="add" aria-label="Add" disabled={disabled} onClick={() => onAction("add_to_queue", { uri: item.uri, mode: "end" })}><PlayerIcon name="add" /></button>
      </div>}
    </li>)}</SongList>}
  </section>;
}
