import { useEffect, useState } from "react";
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

  useEffect(() => {
    const term = query.trim();
    if (!term || disabled) return;

    let active = true;
    const timer = setTimeout(() => {
      void searchMusic(term).then(found => {
        if (!active) return;
        setError("");
        setResults([...found.tracks, ...found.albums, ...found.playlists]);
      }).catch(() => {
        if (!active) return;
        setResults([]);
        setError("Search failed. Please try again.");
      });
    }, 2000);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [query, disabled]);

  return <section aria-label={canAdd ? "Add to queue" : "Search music"}>
    <form role="search" className="search-row" onSubmit={event => event.preventDefault()}>
      <input type="search" aria-label={canAdd ? "Find music to queue" : "Find music"} value={query} onChange={event => {
        setQuery(event.target.value);
        setResults([]);
        setError("");
      }} placeholder="Title or artist" />
    </form>
    {error && <p role="alert" className="notice">{error}</p>}
    {results.length > 0 && <SongList label="Search results">{results.map(item => <li className="song" key={item.uri}>
      <div className="song-text"><b>{item.title || "Unknown title"}</b>{item.artist && <span>{item.artist}</span>}</div>
      {canAdd && <div className="song-actions">
        <button className="add" aria-label="Add" disabled={disabled} onClick={() => onAction("add_to_queue", { uri: item.uri, mode: "end" })}><PlayerIcon name="add" /></button>
      </div>}
    </li>)}</SongList>}
  </section>;
}
