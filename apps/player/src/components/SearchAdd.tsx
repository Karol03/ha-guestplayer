import { useEffect, useId, useRef, useState } from "react";
import { useMessages } from "../localization/LocaleProvider";
import { searchArtworkUrl, searchMusic } from "../services/playerApi";
import type { SearchResults } from "../services/playerApi";
import { PlayerIcon } from "./PlayerIcon";
import { SongList } from "./SongList";

interface Props {
  canAdd: boolean;
  disabled: boolean;
  onAction: (action: string, params?: Record<string, unknown>) => void;
}

const categories = [
  { key: "songs", bucket: "tracks", empty: "noSongs" },
  { key: "artists", bucket: "artists", empty: "noArtists" },
  { key: "playlists", bucket: "playlists", empty: "noPlaylists" },
] as const;
type Category = typeof categories[number]["key"];
type SearchState = { status: "idle" | "loading" | "error" } | { status: "done"; results: SearchResults };

function SearchArtwork({ src }: { src?: string }) {
  const [state, setState] = useState<"pending" | "loaded" | "failed">("pending");
  return <div className="search-artwork" aria-hidden="true">
    {state !== "loaded" && <svg viewBox="0 0 32 32" focusable="false">
      <circle cx="16" cy="16" r="15" />
      <circle cx="16" cy="16" r="11" fill="none" stroke="var(--cream)" strokeOpacity=".35" />
      <circle cx="16" cy="16" r="8" fill="none" stroke="var(--cream)" strokeOpacity=".35" />
      <circle cx="16" cy="16" r="5" fill="var(--red)" />
      <circle cx="16" cy="16" r="1.5" fill="var(--cream)" />
    </svg>}
    {src && state !== "failed" && <img
      src={src} alt="" hidden={state !== "loaded"}
      onLoad={() => setState("loaded")} onError={() => setState("failed")}
    />}
  </div>;
}

export function SearchAdd({ canAdd, disabled, onAction }: Props) {
  const text = useMessages();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<Category>("songs");
  const [search, setSearch] = useState<SearchState>({ status: "idle" });
  const submitSearch = useRef<(() => void) | null>(null);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const id = useId();

  useEffect(() => {
    const term = query.trim();
    if (!term || disabled) {
      setSearch(current => current.status === "loading" ? { status: "idle" } : current);
      return;
    }

    let active = true;
    let pending = false;
    const runSearch = () => {
      if (pending) return;
      clearTimeout(timer);
      pending = true;
      setSearch({ status: "loading" });
      void searchMusic(term).then(found => {
        if (!active) return;
        setSearch({ status: "done", results: found });
      }).catch(() => {
        if (!active) return;
        setSearch({ status: "error" });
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

  const results = search.status === "done" ? search.results : null;
  const hasMatches = results && categories.some(({ bucket }) => results[bucket].length > 0);

  return <section aria-label={canAdd ? text.addToQueue : text.searchMusic}>
    <form role="search" className="search-row" onSubmit={event => {
      event.preventDefault();
      submitSearch.current?.();
    }}>
      <input type="search" enterKeyHint="search" aria-label={canAdd ? text.findMusicToQueue : text.findMusic} value={query} onChange={event => {
        setQuery(event.target.value);
        setSearch({ status: "idle" });
      }} placeholder={text.titleOrArtist} />
    </form>
    {search.status === "error" && <p role="alert" className="notice">{text.searchFailed}</p>}
    {search.status === "loading" && <p role="status" className="search-loading">{text.searching}</p>}
    {results && <>
      <div className="search-tabs" role="tablist" aria-label={text.searchCategories}>
        {categories.map(({ key }, index) => <button
          key={key} type="button" role="tab" id={`${id}-${key}-tab`} aria-controls={`${id}-${key}-panel`}
          aria-selected={category === key} tabIndex={category === key ? 0 : -1}
          ref={node => { tabs.current[index] = node; }}
          onClick={() => setCategory(key)}
          onKeyDown={event => {
            const last = categories.length - 1;
            let next: number;
            switch (event.key) {
              case "ArrowLeft": next = index === 0 ? last : index - 1; break;
              case "ArrowRight": next = index === last ? 0 : index + 1; break;
              case "Home": next = 0; break;
              case "End": next = last; break;
              default: return;
            }
            event.preventDefault();
            setCategory(categories[next].key);
            tabs.current[next]?.focus();
          }}
        >{text[key]}</button>)}
      </div>
      {categories.map(({ key, bucket, empty }) => <div
        key={key} role="tabpanel" id={`${id}-${key}-panel`} aria-labelledby={`${id}-${key}-tab`}
        hidden={category !== key} tabIndex={0}
      >
        {category === key && (results[bucket].length === 0
          ? <p role="status" className="notice">{hasMatches ? text[empty] : text.noResults}</p>
          : <SongList label={text.searchResults}>{results[bucket].map(item => <li className="song search-result" key={item.result_id}>
            <SearchArtwork src={item.has_artwork ? searchArtworkUrl(item.result_id) : undefined} />
            <div className="song-text"><b>{item.title || text.unknownTitle}</b>{item.artist && <span>{item.artist}</span>}</div>
            {canAdd && item.can_queue && <div className="song-actions">
              <button className="add" aria-label={text.add} disabled={disabled} onClick={() => onAction("add_to_queue", { result_id: item.result_id, mode: "end" })}><PlayerIcon name="add" /></button>
            </div>}
          </li>)}</SongList>)}
      </div>)}
    </>}
  </section>;
}
