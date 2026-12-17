import { useEffect, useRef, useState } from "react";
import { useMessages } from "../localization/LocaleProvider";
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
  const text = useMessages();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchItem[]>([]);
  const [status, setStatus] = useState<"idle" | "loading" | "done" | "error">("idle");
  const submitSearch = useRef<(() => void) | null>(null);

  useEffect(() => {
    const term = query.trim();
    if (!term || disabled) {
      setStatus(current => current === "loading" ? "idle" : current);
      return;
    }

    let active = true;
    let pending = false;
    const runSearch = () => {
      if (pending) return;
      clearTimeout(timer);
      pending = true;
      setStatus("loading");
      setResults([]);
      void searchMusic(term).then(found => {
        if (!active) return;
        setResults([...found.tracks, ...found.albums, ...found.playlists]);
        setStatus("done");
      }).catch(() => {
        if (!active) return;
        setStatus("error");
      }).finally(() => {
        pending = false;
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

  return <section aria-label={canAdd ? text.addToQueue : text.searchMusic}>
    <form role="search" className="search-row" onSubmit={event => {
      event.preventDefault();
      submitSearch.current?.();
    }}>
      <input type="search" enterKeyHint="search" aria-label={canAdd ? text.findMusicToQueue : text.findMusic} value={query} onChange={event => {
        setQuery(event.target.value);
        setResults([]);
        setStatus("idle");
      }} placeholder={text.titleOrArtist} />
    </form>
    {status === "error" && <p role="alert" className="notice">{text.searchFailed}</p>}
    {status === "loading" && <p role="status" className="search-loading">{text.searching}</p>}
    {status === "done" && results.length === 0 && <p role="status" className="notice">{text.noResults}</p>}
    {results.length > 0 && <SongList label={text.searchResults}>{results.map(item => <li className="song" key={item.uri}>
      <div className="song-text"><b>{item.title || text.unknownTitle}</b>{item.artist && <span>{item.artist}</span>}</div>
      {canAdd && <div className="song-actions">
        <button className="add" aria-label={text.add} disabled={disabled} onClick={() => onAction("add_to_queue", { uri: item.uri, mode: "end" })}><PlayerIcon name="add" /></button>
      </div>}
    </li>)}</SongList>}
  </section>;
}
