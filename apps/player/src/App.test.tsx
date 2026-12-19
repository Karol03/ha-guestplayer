import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { App } from "./App";

const sockets: FakeSocket[] = [];
class FakeSocket {
  onopen: (() => void) | null = null;
  onclose: ((event: { code: number }) => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  send = vi.fn();
  close = vi.fn();
  constructor() { sockets.push(this); }
}
const connect = () => act(() => sockets.at(-1)!.onopen?.());

beforeEach(() => { sockets.length = 0; vi.stubGlobal("WebSocket", FakeSocket); });
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

const maState = {
  connection: { status: "connected", last_synced_at: null },
  player: { name: "Kitchen", state: "playing", volume: 30, muted: false },
  track: { title: "Song", artist: "Artist", album: null, duration: 100, position_seconds: 5 },
  queue: [{ queue_item_id: "a", position: 0, title: "One", artist: null }],
};
const ALL = ["playback_control", "track_navigation", "seek", "volume", "search", "queue_add", "queue_visibility", "queue_edit", "queue_clear"];

function stubApi(privileges: string[], state: unknown = maState) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url.includes("/session")) return new Response(JSON.stringify({ privileges }));
    if (url.includes("/player/state")) return new Response(JSON.stringify(state));
    if (url.includes("/player/actions")) return new Response(JSON.stringify({ applied: true, status: "ok" }));
    return new Response("{}", { status: 500 });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
const actions = (fetchMock: ReturnType<typeof stubApi>) => fetchMock.mock.calls
  .filter(([url]) => String(url).includes("/player/actions")).map(([, init]) => JSON.parse(String(init?.body)));

const mixedResults = {
  tracks: [{ result_id: "track-result", can_queue: true, title: "Shared Name", artist: "Song Credit" }],
  artists: [{ result_id: "artist-result", can_queue: false, title: "Shared Name", artist: null }],
  albums: [{ result_id: "album-result", can_queue: true, title: "Standalone Album", artist: null }],
  playlists: [{ result_id: "playlist-result", can_queue: true, title: "Guest Mix", artist: null }],
};
const emptyResults = { tracks: [], albums: [], playlists: [], artists: [] };

const pushState = (state: typeof maState) => act(() => sockets.at(-1)!.onmessage?.({
  data: JSON.stringify({ type: "state", ...state }),
}));

test("keeps the live queue when an older HTTP snapshot arrives later", async () => {
  const fetchMock = stubApi(["queue_visibility"]);
  const base = fetchMock.getMockImplementation()!;
  let resolveState!: (response: Response) => void;
  const pendingState = new Promise<Response>(resolve => { resolveState = resolve; });
  fetchMock.mockImplementation(async (url, init) => url.includes("/player/state") ? pendingState : base(url, init));

  render(<App />);
  await connect();
  pushState({ ...maState, queue: [{ ...maState.queue[0], queue_item_id: "b", title: "Two" }] });
  expect(await screen.findByText("Two")).toBeVisible();
  await act(async () => { resolveState(new Response(JSON.stringify(maState))); });
  expect(screen.getByLabelText("Queue")).toHaveTextContent("Two");
});

test.each([["en", "Hey"], ["pl", "Hej"]] as const)("greets the guest with their mark in %s", async (locale, greeting) => {
  const base = stubApi(["search"]).getMockImplementation()!;
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => url.includes("/session")
    ? new Response(JSON.stringify({ privileges: ["search"], marker: { color_id: 2, mark_id: 5 } }))
    : base(url, init)));
  render(<App initialLocale={locale} />);
  const line = (await screen.findByText(new RegExp(`^${greeting}`)));
  expect(line).toHaveTextContent(`${greeting} !`);
  expect(line.querySelector("svg.user-mark path")).toHaveAttribute("color", "#9C2638");
  expect(line.compareDocumentPosition(screen.getByRole("searchbox")) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
});

test("shows the access-ended state when the API answers 401", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 401 })));
  render(<App />);
  await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Your access has ended"));
});

test.each([
  [401, "Twój dostęp wygasł"],
  [404, "Aby korzystać z odtwarzacza, potrzebujesz aktywnego zaproszenia."],
])("localizes access feedback without a selector when the session returns %i", async (status, message) => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status })));
  vi.stubGlobal("navigator", { languages: ["pl-PL"] });
  render(<App />);
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent(message);
  expect(document.documentElement).toHaveAttribute("lang", "pl");
  expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
  expect(screen.queryByRole("searchbox")).not.toBeInTheDocument();
});

test.each([
  ["en", "Pause", "Playback is unavailable. Please try again."],
  ["pl", "Wstrzymaj", "Odtwarzanie jest niedostępne. Spróbuj ponownie."],
] as const)("localizes action errors in %s without exposing service text", async (locale, pause, message) => {
  const fetchMock = stubApi(ALL);
  const base = fetchMock.getMockImplementation()!;
  fetchMock.mockImplementation(async (url, init) => url.includes("/actions")
    ? new Response(JSON.stringify({ applied: false, status: "unavailable", message: "Internal service detail" }))
    : base(url, init));
  render(<App initialLocale={locale} />);
  await connect();
  fireEvent.click(await screen.findByRole("button", { name: pause }));
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent(message);
  expect(alert).not.toHaveTextContent("Internal service detail");
});

test("keeps Polish query and metadata intact and localizes the empty search state", async () => {
  const fetchMock = stubApi(ALL);
  const base = fetchMock.getMockImplementation()!;
  const term = "Zażółć gęślą jaźń + & %";
  fetchMock.mockImplementation(async (url, init) => {
    if (!url.includes("/search")) return base(url, init);
    const tracks = new URL(url, "http://localhost").searchParams.get("q") === term
      ? [{ result_id: "polish-result", can_queue: true, title: "Zażółć gęślą jaźń", artist: "Łąki Łan" }] : [];
    return Response.json({ tracks, albums: [], playlists: [], artists: [] });
  });
  render(<App initialLocale="pl" />);
  await connect();
  const search = await screen.findByRole("searchbox");
  fireEvent.change(search, { target: { value: term } });
  fireEvent.submit(screen.getByRole("search"));
  expect(await screen.findByText("Zażółć gęślą jaźń")).toBeVisible();
  expect(screen.getByText("Łąki Łan")).toBeVisible();
  expect(search).toHaveValue(term);
  expect(fetchMock.mock.calls.some(([url]) => url.endsWith(`q=${encodeURIComponent(term)}`))).toBe(true);

  fireEvent.change(search, { target: { value: "Brak" } });
  fireEvent.submit(screen.getByRole("search"));
  expect(await screen.findByText("Brak wyników.")).toBeVisible();

  pushState({ ...maState, queue: [{ ...maState.queue[0], queue_item_id: "ł", title: "Żółty liść" }] });
  expect(within(screen.getByLabelText("Kolejka")).getByText("Żółty liść")).toBeVisible();
});

test("renders sections in order and toggles play/stop", async () => {
  const fetchMock = stubApi(ALL);
  render(<App />);
  await connect();
  await screen.findByText("Song");
  const names = ["Now playing", "Track progress", "Playback controls", "Player volume", "Add to queue", "Queue"];
  const nodes = names.map(n => screen.getByLabelText(n));
  nodes.slice(1).forEach((node, i) => expect(nodes[i].compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy());
  fireEvent.click(screen.getByRole("button", { name: "Stop" }));
  await waitFor(() => expect(actions(fetchMock)).toContainEqual({ action: "stop", params: {} }));
});

test("uses the current track title as the main heading, including long titles", async () => {
  const title = "Everything in Its Right Place";
  stubApi(ALL, { ...maState, track: { ...maState.track, title } });
  render(<App />);
  await connect();
  expect(await screen.findByRole("heading", { name: title, level: 1 })).toHaveClass("long");
  expect(screen.getByText("Artist")).toBeVisible();
});

test("shows an empty state without a track and Play when idle", async () => {
  stubApi(["playback_control"], { ...maState, track: null, player: { ...maState.player, state: "idle" } });
  render(<App />);
  await connect();
  expect(await screen.findByText(/Nothing playing/)).toHaveTextContent("search");
  expect(screen.getByRole("button", { name: "Play" })).toBeInTheDocument();
});

test("privileges gate controls, volume, search and queue", async () => {
  const fetchMock = stubApi(["playback_control", "queue_visibility"]);
  render(<App />);
  await connect();
  const controls = await screen.findByLabelText("Playback controls");
  expect(within(controls).getByRole("button", { name: "Stop" })).toBeInTheDocument();
  expect(within(controls).queryByRole("button", { name: "Next" })).not.toBeInTheDocument();
  expect(within(controls).queryByRole("button", { name: "Previous" })).not.toBeInTheDocument();
  expect(screen.queryByLabelText("Player volume")).not.toBeInTheDocument();
  expect(screen.queryByLabelText("Add to queue")).not.toBeInTheDocument();
  expect(await screen.findByLabelText("Queue")).toHaveTextContent("One");
  expect(screen.queryByRole("button", { name: "Clear queue" })).not.toBeInTheDocument();
  fireEvent.click(within(controls).getByRole("button", { name: "Mute" }));
  await waitFor(() => expect(actions(fetchMock)).toContainEqual({ action: "mute", params: { muted: true } }));
});

test("shows the initial volume only after player state arrives", async () => {
  const fetchMock = stubApi(["volume"]);
  const base = fetchMock.getMockImplementation()!;
  const state = { ...maState, player: { ...maState.player, volume: 0 } };
  let resolveState!: (response: Response) => void;
  const pendingState = new Promise<Response>(resolve => { resolveState = resolve; });
  fetchMock.mockImplementation(async (url, init) => url.includes("/player/state") ? pendingState : base(url, init));

  render(<App />);
  const slider = await screen.findByLabelText("Player volume");
  expect(slider).toBeDisabled();
  expect(slider).toHaveAttribute("aria-valuetext", "Volume unavailable");
  expect(screen.queryByText(/^\d+%$/)).not.toBeInTheDocument();

  await act(async () => { resolveState(new Response(JSON.stringify(state))); });
  expect(screen.getByText("0%")).toBeVisible();
  expect(slider).toHaveAttribute("aria-valuetext", "0%");
});

test("track navigation does not grant seeking or muting, and volume uses whole steps", async () => {
  const fetchMock = stubApi(["track_navigation", "volume"]);
  render(<App />);
  await connect();
  const controls = await screen.findByLabelText("Playback controls");
  expect(within(controls).getByRole("button", { name: "Next" })).toBeInTheDocument();
  expect(screen.queryByLabelText("Seek")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Mute" })).not.toBeInTheDocument();
  const slider = screen.getByLabelText("Player volume");
  expect(slider).toHaveAttribute("min", "1");
  expect(slider).toHaveAttribute("max", "70");
  expect(slider).toHaveAttribute("step", "1");
  fireEvent.change(slider, { target: { value: "31" } });
  await waitFor(() => expect(actions(fetchMock)).toContainEqual({ action: "set_volume", params: { volume: 31 } }));
  expect(screen.queryByLabelText("Queue")).not.toBeInTheDocument();
});

test("live volume updates remain visible while the volume slider has keyboard focus", async () => {
  const fetchMock = stubApi(["volume"]);
  render(<App />);
  await connect();
  await screen.findByText("30%");
  const slider = screen.getByLabelText("Player volume");
  slider.focus();
  await act(async () => { fireEvent.change(slider, { target: { value: "31" } }); });
  expect(actions(fetchMock)).toEqual([{ action: "set_volume", params: { volume: 31 } }]);

  pushState({ ...maState, player: { ...maState.player, volume: 45 } });
  expect(slider).toHaveValue("45");
  expect(screen.getByText("45%")).toBeVisible();
});

test("scrubbing previews the selected position through live updates and seeks once on release", async () => {
  const fetchMock = stubApi(["seek"]);
  const base = fetchMock.getMockImplementation()!;
  let finishSeek!: () => void;
  const seekResult = new Promise<void>(resolve => { finishSeek = resolve; });
  fetchMock.mockImplementation(async (url, init) => {
    if (url.includes("/player/actions")) await seekResult;
    return base(url, init);
  });
  render(<App />);
  await connect();
  await screen.findByText("Song");
  const slider = screen.getByLabelText("Seek");
  fireEvent.pointerDown(slider);
  await act(async () => { fireEvent.change(slider, { target: { value: "20" } }); });
  pushState({ ...maState, track: { ...maState.track, position_seconds: 6 } });
  expect(slider).toHaveValue("20");
  expect(screen.getByText("00:20")).toBeVisible();
  await act(async () => { fireEvent.change(slider, { target: { value: "42" } }); });
  expect(actions(fetchMock)).toEqual([]);
  fireEvent.pointerUp(document.body);
  expect(actions(fetchMock)).toEqual([{ action: "seek", params: { position_seconds: 42 } }]);
  expect(slider).toHaveValue("42");
  pushState({ ...maState, track: { ...maState.track, position_seconds: 43 } });
  await act(async () => { finishSeek(); });
  expect(slider).toHaveValue("43");
});

test("canceling a seek drag restores the live position without sending an action", async () => {
  const fetchMock = stubApi(["seek"]);
  render(<App />);
  await connect();
  await screen.findByText("Song");
  const slider = screen.getByLabelText("Seek");
  fireEvent.pointerDown(slider);
  fireEvent.change(slider, { target: { value: "30" } });
  fireEvent.pointerCancel(slider);
  expect(slider).toHaveValue("5");
  expect(actions(fetchMock)).toEqual([]);
});

test("offline disables controls and shows a banner; reconnect refetches state", async () => {
  const fetchMock = stubApi(ALL);
  render(<App />);
  await connect();
  await screen.findByText("Song");
  const stateCalls = () => fetchMock.mock.calls.filter(([url]) => String(url).includes("/player/state")).length;
  const before = stateCalls();
  act(() => sockets.at(-1)!.onclose?.({ code: 1006 }));
  expect(screen.getByText(/offline/i)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Stop" })).toBeDisabled();
  await act(async () => { await new Promise(r => setTimeout(r, 1100)); });
  await connect();
  await waitFor(() => expect(stateCalls()).toBeGreaterThan(before));
  expect(screen.getByRole("button", { name: "Stop" })).toBeEnabled();
});

test("a failed action shows a friendly error", async () => {
  const fetchMock = stubApi(ALL);
  fetchMock.mockImplementation(async (url: string) => {
    if (url.includes("/session")) return new Response(JSON.stringify({ privileges: ALL }));
    if (url.includes("/player/state")) return new Response(JSON.stringify(maState));
    return new Response("{}", { status: 500 });
  });
  render(<App />);
  await connect();
  fireEvent.click(await screen.findByRole("button", { name: "Stop" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Please try again");
});

test("search waits two seconds after the last edit and ignores a cleared query", async () => {
  const fetchMock = stubApi(["search"]);
  const base = fetchMock.getMockImplementation()!;
  let resolveSearch!: (response: Response) => void;
  const pendingSearch = new Promise<Response>(resolve => { resolveSearch = resolve; });
  fetchMock.mockImplementation(async (url, init) => url.includes("/player/search") ? pendingSearch : base(url, init));
  const searches = () => fetchMock.mock.calls.map(([url]) => url).filter(url => url.includes("/player/search"));

  render(<App />);
  await connect();
  const input = await screen.findByRole("searchbox", { name: "Find music" });
  expect(screen.queryByRole("button", { name: "Search" })).not.toBeInTheDocument();

  vi.useFakeTimers();
  fireEvent.change(input, { target: { value: "po" } });
  await act(() => vi.advanceTimersByTimeAsync(1500));
  fireEvent.change(input, { target: { value: "portishead" } });
  await act(() => vi.advanceTimersByTimeAsync(1999));
  expect(searches()).toEqual([]);
  await act(() => vi.advanceTimersByTimeAsync(1));
  expect(searches()).toEqual(["/api/v1/player/search?q=portishead"]);
  expect(screen.getByRole("status")).toHaveTextContent("Searching");

  fireEvent.change(input, { target: { value: "" } });
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  await act(async () => {
    resolveSearch(Response.json({ ...emptyResults, tracks: [{ result_id: "found", can_queue: true, title: "Found", artist: null }] }));
    await vi.advanceTimersByTimeAsync(2000);
  });
  expect(searches()).toHaveLength(1);
  expect(screen.queryByText("Found")).not.toBeInTheDocument();
});

test("keyboard search submits immediately and shows loading until results arrive", async () => {
  const fetchMock = stubApi(["search"]);
  const base = fetchMock.getMockImplementation()!;
  let resolveSearch!: (response: Response) => void;
  const pendingSearch = new Promise<Response>(resolve => { resolveSearch = resolve; });
  fetchMock.mockImplementation(async (url, init) => url.includes("/player/search") ? pendingSearch : base(url, init));
  const searches = () => fetchMock.mock.calls.map(([url]) => url).filter(url => url.includes("/player/search"));

  render(<App />);
  await connect();
  const input = await screen.findByRole("searchbox", { name: "Find music" });
  const form = screen.getByRole("search");
  vi.useFakeTimers();
  fireEvent.change(input, { target: { value: "  portishead  " } });
  expect(searches()).toEqual([]);
  expect(screen.queryByRole("status")).not.toBeInTheDocument();

  fireEvent.submit(form);
  expect(searches()).toEqual(["/api/v1/player/search?q=portishead"]);
  expect(input).toHaveAttribute("enterkeyhint", "search");
  expect(screen.getByRole("status")).toHaveTextContent("Searching");
  expect(screen.queryByRole("list", { name: "Search results" })).not.toBeInTheDocument();
  fireEvent.submit(form);
  await act(() => vi.advanceTimersByTimeAsync(2000));
  expect(searches()).toHaveLength(1);

  await act(async () => {
    resolveSearch(Response.json({ ...emptyResults, tracks: [{ result_id: "found", can_queue: true, title: "Found", artist: null }] }));
  });
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  expect(screen.getByRole("list", { name: "Search results" })).toHaveTextContent("Found");
});

test("defaults to Songs and switches result types without another search", async () => {
  const fetchMock = stubApi(["search"]);
  const base = fetchMock.getMockImplementation()!;
  fetchMock.mockImplementation(async (url, init) => url.includes("/player/search") ? Response.json(mixedResults) : base(url, init));
  render(<App initialLocale="en" />);
  await connect();
  fireEvent.change(await screen.findByRole("searchbox"), { target: { value: "mixed search" } });
  fireEvent.submit(screen.getByRole("search"));

  const tabs = within(await screen.findByRole("tablist", { name: "Search categories" }));
  const [songs, artists, playlists] = tabs.getAllByRole("tab");
  expect([songs, artists, playlists].map(tab => tab.textContent)).toEqual(["Songs", "Artists", "Playlists"]);
  expect(songs).toHaveAttribute("aria-selected", "true");
  expect(screen.getByRole("tabpanel", { name: "Songs" })).toHaveTextContent("Song Credit");
  expect(songs).toHaveAttribute("tabindex", "0");
  songs.focus();
  fireEvent.keyDown(songs, { key: "ArrowRight" });
  expect(artists).toHaveFocus();
  expect(artists).toHaveAttribute("aria-selected", "true");
  expect(screen.getByRole("tabpanel", { name: "Artists" })).toHaveTextContent("Shared Name");
  expect(screen.queryByText("Song Credit")).not.toBeInTheDocument();

  fireEvent.click(playlists);
  expect(screen.getByRole("tabpanel", { name: "Playlists" })).toHaveTextContent("Guest Mix");
  expect(screen.queryByText("Shared Name")).not.toBeInTheDocument();
  fireEvent.keyDown(playlists, { key: "ArrowRight" });
  expect(songs).toHaveFocus();
  fireEvent.keyDown(songs, { key: "End" });
  expect(playlists).toHaveFocus();
  fireEvent.keyDown(playlists, { key: "Home" });
  expect(songs).toHaveFocus();
  expect(screen.queryByText("Standalone Album")).not.toBeInTheDocument();
  expect(fetchMock.mock.calls.filter(([url]) => url.includes("/player/search"))).toHaveLength(1);
});

test("associates decorative artwork with the active result and drops it when the query changes", async () => {
  const fetchMock = stubApi(["search"]);
  const base = fetchMock.getMockImplementation()!;
  const withArtwork = {
    tracks: [
      ...mixedResults.tracks.map(item => ({ ...item, has_artwork: true, artwork_source: "spotify" })),
      { ...mixedResults.tracks[0], result_id: "duplicate-title", has_artwork: true, artwork_source: "youtube" },
    ],
    artists: mixedResults.artists.map(item => ({ ...item, has_artwork: true })),
    playlists: mixedResults.playlists.map(item => ({ ...item, has_artwork: true })),
    albums: mixedResults.albums,
  };
  fetchMock.mockImplementation(async (url, init) => {
    if (url.endsWith("q=artwork")) return Response.json(withArtwork);
    if (url.endsWith("q=replacement")) return Response.json(mixedResults);
    return base(url, init);
  });
  const { container } = render(<App initialLocale="en" />);
  await connect();
  const input = await screen.findByRole("searchbox");
  const submit = (value: string) => {
    fireEvent.change(input, { target: { value } });
    fireEvent.submit(screen.getByRole("search"));
  };
  const images = () => [...container.querySelectorAll<HTMLImageElement>(".search-artwork img")];
  const expectSources = (ids: string[]) => {
    expect(images().map(img => img.getAttribute("src"))).toEqual(
      ids.map(id => `/api/v1/player/search-artwork/${id}`),
    );
    for (const img of images()) {
      expect(img).toHaveAttribute("alt", "");
      expect(img.tabIndex).toBe(-1);
    }
  };
  submit("artwork");
  await screen.findByRole("tabpanel", { name: "Songs" });
  expectSources(["track-result", "duplicate-title"]);
  const stains = () => Array.from(container.querySelectorAll(".search-artwork-stain"));
  const stainColors = () => stains().map(stain => stain.querySelector("path")?.getAttribute("fill"));
  expect(stains()).toHaveLength(0);
  images().forEach(image => fireEvent.load(image));
  expect(stainColors()).toEqual(["#246B42", "#921F22"]);
  for (const stain of stains()) {
    expect(stain.closest("[aria-hidden='true']")).not.toBeNull();
    expect(stain).toHaveAttribute("focusable", "false");
  }
  fireEvent.click(screen.getByRole("tab", { name: "Artists" }));
  expectSources(["artist-result"]);
  expect(stains()).toHaveLength(0);
  fireEvent.load(images()[0]);
  expect(stainColors()).toEqual(["#8C8171"]);
  fireEvent.click(screen.getByRole("tab", { name: "Playlists" }));
  expectSources(["playlist-result"]);
  expect(stains()).toHaveLength(0);

  const previous = images()[0];
  submit("replacement");
  await screen.findByText("Guest Mix");
  fireEvent.load(previous);
  expectSources([]);
  expect(stains()).toHaveLength(0);
  fireEvent.change(input, { target: { value: "" } });
  expect(container.querySelector(".search-artwork")).not.toBeInTheDocument();
});

test("keeps the vinyl placeholder during loading and on failure without blocking queue actions", async () => {
  const fetchMock = stubApi(["search", "queue_add", "queue_visibility"], {
    ...maState, track: { ...maState.track, title: "Shared Name" },
  });
  const base = fetchMock.getMockImplementation()!;
  fetchMock.mockImplementation(async (url, init) => {
    if (url.endsWith("q=artwork")) return Response.json({
      ...emptyResults, tracks: [
        { ...mixedResults.tracks[0], has_artwork: true, artwork_source: "constructor" },
        { ...mixedResults.tracks[0], result_id: "missing", title: "Missing Artwork" },
      ],
    });
    if (url.endsWith("q=empty")) return Response.json(emptyResults);
    if (url.endsWith("q=error")) return new Response(null, { status: 502 });
    return base(url, init);
  });
  const { container } = render(<App initialLocale="en" />);
  await connect();
  const input = await screen.findByRole("searchbox");
  const submit = (value: string) => {
    fireEvent.change(input, { target: { value } });
    fireEvent.submit(screen.getByRole("search"));
  };
  const vinyl = (row: Element) => row.querySelector(".search-artwork svg");
  submit("artwork");
  const [available, missing] = within(await screen.findByRole("list", { name: "Search results" })).getAllByRole("listitem");
  const image = available.querySelector("img")!;
  expect(image).not.toBeVisible();
  expect(vinyl(available)).toBeVisible();
  expect(vinyl(missing)).toBeVisible();
  expect(container.querySelector(".search-artwork-stain")).not.toBeInTheDocument();
  expect(missing.querySelector("img")).not.toBeInTheDocument();
  fireEvent.click(within(available).getByRole("button", { name: "Add" }));
  await waitFor(() => expect(actions(fetchMock)).toEqual([
    { action: "add_to_queue", params: { result_id: "track-result", mode: "end" } },
  ]));
  fireEvent.error(image);
  expect(image).not.toBeInTheDocument();
  expect(vinyl(available)).toBeVisible();
  expect(container.querySelector(".search-artwork-stain")).not.toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();

  submit("empty");
  expect(container.querySelector(".search-artwork")).not.toBeInTheDocument();
  expect(await screen.findByText("No results found.")).toBeVisible();
  expect(container.querySelector(".search-artwork")).not.toBeInTheDocument();
  submit("artwork");
  const [newRow] = within(await screen.findByRole("list", { name: "Search results" })).getAllByRole("listitem");
  const newImage = newRow.querySelector("img")!;
  expect(vinyl(newRow)).toBeVisible();
  fireEvent.load(newImage);
  expect(newImage).toBeVisible();
  expect(vinyl(newRow)).not.toBeInTheDocument();
  expect(newRow.querySelector(".search-artwork-stain path")).toHaveAttribute("fill", "#8C8171");
  for (const name of ["Queue", "Now playing"]) {
    expect(screen.getByRole("region", { name, exact: true }).querySelector(".search-artwork")).not.toBeInTheDocument();
  }
  submit("error");
  expect(await screen.findByRole("alert")).toHaveTextContent("Search failed.");
  expect(container.querySelector(".search-artwork")).not.toBeInTheDocument();
});

test.each([
  ["en", "Songs", "Artists", "No matching songs.", "No results found.", "Search failed."],
  ["pl", "Utwory", "Wykonawcy", "Brak pasujących utworów.", "Brak wyników.", "Wyszukiwanie nie powiodło się."],
] as const)("distinguishes category emptiness, overall emptiness, and failures in %s", async (
  locale, songs, artists, noSongs, noResults, failure,
) => {
  const fetchMock = stubApi(["search"]);
  const base = fetchMock.getMockImplementation()!;
  fetchMock.mockImplementation(async (url, init) => {
    if (!url.includes("/player/search")) return base(url, init);
    const query = new URL(url, "http://localhost").searchParams.get("q");
    switch (query) {
      case "artist only": return Response.json({ ...emptyResults, artists: mixedResults.artists });
      case "album only": return Response.json({ ...emptyResults, albums: mixedResults.albums });
      default: return new Response("service failure", { status: 502 });
    }
  });
  render(<App initialLocale={locale} />);
  await connect();
  const input = await screen.findByRole("searchbox");
  const submit = (value: string) => {
    fireEvent.change(input, { target: { value } });
    fireEvent.submit(screen.getByRole("search"));
  };
  submit("artist only");
  expect(await screen.findByText(noSongs)).toBeVisible();
  expect(screen.getByRole("tab", { name: songs, selected: true })).toBeVisible();
  fireEvent.click(screen.getByRole("tab", { name: artists }));
  expect(screen.getByRole("tabpanel", { name: artists })).toHaveTextContent("Shared Name");
  expect(input).toHaveValue("artist only");

  submit("album only");
  expect(await screen.findByText(noResults)).toBeVisible();
  expect(screen.getByRole("tab", { name: artists, selected: true })).toBeVisible();
  expect(screen.queryByText("Standalone Album")).not.toBeInTheDocument();

  submit("search failure");
  expect(await screen.findByRole("alert")).toHaveTextContent(failure);
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  expect(screen.queryByText("Shared Name")).not.toBeInTheDocument();
});

test("retains Playlists and ignores an older search completed after a replacement", async () => {
  const fetchMock = stubApi(["search"]);
  const base = fetchMock.getMockImplementation()!;
  let resolveOld!: (response: Response) => void;
  const old = new Promise<Response>(resolve => { resolveOld = resolve; });
  fetchMock.mockImplementation(async (url, init) => {
    if (url.endsWith("q=old")) return old;
    if (url.endsWith("q=new")) return Response.json({
      ...emptyResults, playlists: [{ result_id: "new-mix", can_queue: true, title: "New Mix", artist: null }],
    });
    return url.includes("/player/search") ? Response.json(mixedResults) : base(url, init);
  });
  render(<App initialLocale="en" />);
  await connect();
  const input = await screen.findByRole("searchbox");
  const submit = (value: string) => {
    fireEvent.change(input, { target: { value } });
    fireEvent.submit(screen.getByRole("search"));
  };
  submit("mixed");
  fireEvent.click(await screen.findByRole("tab", { name: "Playlists" }));
  expect(screen.getByText("Guest Mix")).toBeVisible();
  submit("old");
  expect(screen.getByRole("status")).toHaveTextContent("Searching");
  expect(screen.queryByText("Guest Mix")).not.toBeInTheDocument();
  submit("new");
  expect(await screen.findByText("New Mix")).toBeVisible();
  await act(async () => { resolveOld(Response.json(mixedResults)); });
  expect(screen.getByRole("tabpanel", { name: "Playlists" })).toHaveTextContent("New Mix");
  expect(screen.queryByText("Guest Mix")).not.toBeInTheDocument();
});

test.each([true, false])("search results respect queue_add=%s", async canAdd => {
  const fetchMock = stubApi(canAdd ? ["search", "queue_add"] : ["search"]);
  const base = fetchMock.getMockImplementation()!;
  const searchResults = {
    ...mixedResults,
    tracks: [...mixedResults.tracks, { result_id: "blocked", can_queue: false, title: "Unavailable", artist: null }],
  };
  fetchMock.mockImplementation(async (url, init) => url.includes("/player/search") ? Response.json(searchResults) : base(url, init));
  render(<App initialLocale="en" />);
  await connect();
  const input = await screen.findByRole("searchbox", { name: /Find music/ });
  fireEvent.change(input, { target: { value: "mixed search" } });
  fireEvent.submit(screen.getByRole("search"));
  const songs = within(await screen.findByRole("tabpanel", { name: "Songs" }));
  expect(songs.getByText("Shared Name")).toBeVisible();
  expect(songs.getByText("Unavailable")).toBeVisible();
  expect(songs.queryAllByRole("button", { name: "Add" })).toHaveLength(canAdd ? 1 : 0);
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "performance"] });
  if (canAdd) {
    fireEvent.click(songs.getByRole("button", { name: "Add" }));
    await act(() => vi.advanceTimersByTimeAsync(1000));
  }
  fireEvent.click(screen.getByRole("tab", { name: "Artists" }));
  const artists = within(screen.getByRole("tabpanel", { name: "Artists" }));
  expect(artists.getByText("Shared Name")).toBeVisible();
  expect(artists.queryByRole("button")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("tab", { name: "Playlists" }));
  const playlists = within(screen.getByRole("tabpanel", { name: "Playlists" }));
  expect(playlists.getByText("Guest Mix")).toBeVisible();
  expect(playlists.queryByRole("button", { name: "Add" }) !== null).toBe(canAdd);
  if (canAdd) {
    fireEvent.click(playlists.getByRole("button", { name: "Add" }));
    await act(() => vi.advanceTimersByTimeAsync(1000));
    act(() => sockets.at(-1)!.onclose?.({ code: 1006 }));
    expect(playlists.getByRole("button", { name: "Add" })).toBeDisabled();
  }
  expect(actions(fetchMock)).toEqual(canAdd ? [mixedResults.tracks[0], mixedResults.playlists[0]].map(({ result_id }) => ({
    action: "add_to_queue", params: { result_id, mode: "end" },
  })) : []);
});

test.each(["queue_edit", "queue_clear"])("queue controls respect %s", async privilege => {
  const fetchMock = stubApi(["queue_visibility", "track_navigation", privilege], {
    ...maState, queue: [...maState.queue, { queue_item_id: "b", position: 1, title: "Two", artist: null }],
  });
  render(<App />);
  await connect();
  const queue = within(await screen.findByLabelText("Queue"));
  for (const name of ["Up", "Down", "Remove", "Play"]) expect(queue.queryByRole("button", { name })).not.toBeInTheDocument();
  const grip = queue.queryByRole("button", { name: "Reorder One" });
  const clear = queue.queryByRole("button", { name: "Clear queue" });
  if (privilege === "queue_edit") {
    expect(grip).toBeEnabled();
    expect(clear).not.toBeInTheDocument();
    fireEvent.keyDown(grip!, { key: "ArrowUp" });
    fireEvent.keyDown(grip!, { key: "Delete" });
    fireEvent.keyDown(grip!, { key: "ArrowDown" });
    expect(actions(fetchMock)).toEqual([{ action: "move_item", params: { queue_item_id: "a", new_position: 1 } }]);
  } else {
    expect(grip).not.toBeInTheDocument();
    expect(clear).toBeEnabled();
    const [row] = queue.getAllByRole("listitem");
    fireEvent.keyDown(row, { key: "ArrowDown" });
    fireEvent.keyDown(row, { key: "Delete" });
    expect(actions(fetchMock)).toEqual([{ action: "remove_item", params: { queue_item_id: "a" } }]);
  }
  await waitFor(() => expect(actions(fetchMock)).toHaveLength(1));
});

test("a failed search shows an error", async () => {
  const fetchMock = stubApi(ALL);
  const base = fetchMock.getMockImplementation()!;
  fetchMock.mockImplementation(async (url: string, init?: RequestInit) => url.includes("/player/search")
    ? new Response("{}", { status: 500 }) : base(url, init));
  render(<App />);
  await connect();
  const input = await screen.findByRole("searchbox", { name: /Find music/ });
  vi.useFakeTimers();
  fireEvent.change(input, { target: { value: "x" } });
  await act(() => vi.advanceTimersByTimeAsync(2000));
  expect(screen.getByText("Search failed. Please try again.")).toBeInTheDocument();
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
});

test("shows the no-session state when the session cannot be loaded", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 500 })));
  render(<App />);
  expect(await screen.findByRole("alert")).toHaveTextContent("invitation");
  expect(screen.queryByLabelText("Playback controls")).not.toBeInTheDocument();
});

test("shows a playback unavailable state", async () => {
  stubApi(["playback_control"], { ...maState, connection: { status: "unavailable", last_synced_at: null }, player: null, track: null });
  render(<App />);
  expect(await screen.findByText(/Playback unavailable/)).toBeInTheDocument();
});

test("the track position advances between updates while playing and holds while paused", async () => {
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval", "performance"] });
  stubApi(["seek"]);
  render(<App />);
  await connect();
  await screen.findByText("00:05");
  await act(async () => { vi.advanceTimersByTime(3000); });
  expect(screen.getByText("00:08")).toBeVisible();
  pushState({ ...maState, player: { ...maState.player, state: "paused" }, track: { ...maState.track, position_seconds: 9 } });
  await act(async () => { vi.advanceTimersByTime(3000); });
  expect(screen.getByText("00:09")).toBeVisible();
  expect(screen.getByLabelText("Seek")).toHaveValue("9");
});

test("a released volume keeps its value while the player still reports the old one", async () => {
  const fetchMock = stubApi(["volume"]);
  render(<App />);
  await connect();
  await screen.findByText("30%");
  const slider = screen.getByLabelText("Player volume");
  fireEvent.pointerDown(slider);
  fireEvent.change(slider, { target: { value: "20" } });
  await act(async () => { fireEvent.change(slider, { target: { value: "13" } }); });
  expect(actions(fetchMock)).toEqual([]);
  await act(async () => { fireEvent.pointerUp(document.body); });
  expect(actions(fetchMock)).toEqual([{ action: "set_volume", params: { volume: 13 } }]);
  pushState(maState);
  expect(slider).toHaveValue("13");
  expect(screen.getByText("13%")).toBeVisible();
  pushState({ ...maState, player: { ...maState.player, volume: 13 } });
  pushState({ ...maState, player: { ...maState.player, volume: 30 } });
  expect(slider).toHaveValue("30");
});

test("a released seek keeps its position while the player still reports the old one", async () => {
  const fetchMock = stubApi(["seek"]);
  render(<App />);
  await connect();
  await screen.findByText("Song");
  const slider = screen.getByLabelText("Seek");
  fireEvent.pointerDown(slider);
  await act(async () => { fireEvent.change(slider, { target: { value: "60" } }); });
  await act(async () => { fireEvent.pointerUp(document.body); });
  expect(actions(fetchMock)).toEqual([{ action: "seek", params: { position_seconds: 60 } }]);
  pushState({ ...maState, track: { ...maState.track, position_seconds: 6 } });
  expect(slider).toHaveValue("60");
  pushState({ ...maState, track: { ...maState.track, position_seconds: 60 } });
  pushState({ ...maState, track: { ...maState.track, position_seconds: 20 } });
  expect(slider).toHaveValue("20");
});

test("actions right after another one are ignored for a moment", async () => {
  vi.useFakeTimers({ toFake: ["performance"] });
  const fetchMock = stubApi(ALL);
  render(<App />);
  await connect();
  await screen.findByText("Song");
  fireEvent.click(screen.getByRole("button", { name: "Next" }));
  fireEvent.click(screen.getByRole("button", { name: "Next" }));
  fireEvent.click(screen.getByRole("button", { name: "Mute" }));
  vi.advanceTimersByTime(999);
  fireEvent.click(screen.getByRole("button", { name: "Stop" }));
  expect(actions(fetchMock)).toEqual([{ action: "next", params: {} }]);
  vi.advanceTimersByTime(1);
  fireEvent.click(screen.getByRole("button", { name: "Stop" }));
  await waitFor(() => expect(actions(fetchMock)).toEqual([{ action: "next", params: {} }, { action: "stop", params: {} }]));
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});
