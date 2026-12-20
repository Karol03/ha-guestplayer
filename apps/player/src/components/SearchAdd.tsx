import { UserMark, type TokenMarker } from "@guestplayer/shared";
import { useEffect, useId, useRef, useState } from "react";
import { useMessages } from "../localization/LocaleProvider";
import { searchArtworkUrl, searchMusic } from "../services/playerApi";
import type { ArtworkSource, SearchResults } from "../services/playerApi";
import { PlayerIcon } from "./PlayerIcon";
import { SongList } from "./SongList";

interface Props {
  marker: TokenMarker | null;
  canAdd: boolean;
  disabled: boolean;
  onAction: (action: string, params?: Record<string, unknown>) => void;
  // The dashboard card searches through Home Assistant instead of the guest API.
  onSearch?: (query: string) => Promise<SearchResults>;
  artworkUrl?: (resultId: string) => string | undefined;
}

const categories = [
  { key: "songs", bucket: "tracks", empty: "noSongs" },
  { key: "artists", bucket: "artists", empty: "noArtists" },
  { key: "playlists", bucket: "playlists", empty: "noPlaylists" },
] as const;
type Category = typeof categories[number]["key"];
type SearchState = { status: "idle" | "loading" | "error" } | { status: "done"; results: SearchResults };

const artworkColors: Record<ArtworkSource, string> = {
  spotify: "#246B42",
  youtube: "#921F22",
  apple_music: "#B85459",
  tidal: "#242424",
  local_library: "#435D78",
};

function SearchArtwork({ src, source }: { src?: string; source?: ArtworkSource }) {
  const [state, setState] = useState<"pending" | "loaded" | "failed">("pending");
  const color = source && Object.hasOwn(artworkColors, source) ? artworkColors[source] : "#8C8171";
  return <div className="search-artwork-slot" aria-hidden="true">
    {state === "loaded" && <svg className="search-artwork-stain" viewBox="0 0 100 100" focusable="false">
      <path fill={color} d="M5 38C1 30 1 17 13 13C24 9 30 19 39 15C49 11 56 1 67 4C79 7 76 17 86 23C99 31 98 43 90 53C81 66 99 72 91 84C83 96 65 88 55 94C43 101 34 90 25 86C16 82 5 87 4 75C3 63 13 55 5 38Z" />
    </svg>}
    <div className="search-artwork">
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
    </div>
  </div>;
}

export function SearchAdd({
  marker, canAdd, disabled, onAction, onSearch = searchMusic, artworkUrl = searchArtworkUrl,
}: Props) {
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
      void onSearch(term).then(found => {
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
  }, [query, disabled, onSearch]);

  const results = search.status === "done" ? search.results : null;
  const hasMatches = results && categories.some(({ bucket }) => results[bucket].length > 0);

  return <section aria-label={canAdd ? text.addToQueue : text.searchMusic}>
    {marker && <p className="greeting">{text.greeting} <UserMark marker={marker} />!</p>}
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
            <SearchArtwork
              src={item.has_artwork ? artworkUrl(item.result_id) : undefined}
              source={item.artwork_source}
            />
            <div className="song-text"><b>{item.title || text.unknownTitle}</b>{item.artist && <span>{item.artist}</span>}</div>
            {canAdd && item.can_queue && <div className="song-actions">
              <button className="add" aria-label={text.add} disabled={disabled} onClick={() => onAction("add_to_queue", { result_id: item.result_id, mode: "end" })}><PlayerIcon name="add" /></button>
            </div>}
          </li>)}</SongList>)}
      </div>)}
    </>}
  </section>;
}
