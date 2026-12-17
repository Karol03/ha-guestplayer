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
afterEach(() => vi.unstubAllGlobals());

const maState = {
  connection: { status: "connected", last_synced_at: null },
  player: { name: "Kitchen", state: "playing", volume: 30, muted: false },
  track: { title: "Song", artist: "Artist", album: null, duration: 100, position_seconds: 5 },
  queue: [{ queue_item_id: "a", position: 0, title: "One", artist: null }],
};
const ALL = ["stop", "forward", "volume", "queuing", "queue_visibility", "queue_operations"];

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

test("shows the access-ended state when the API answers 401", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 401 })));
  render(<App />);
  await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Your access has ended"));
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

test("shows a cover placeholder when a track is playing", async () => {
  stubApi(ALL);
  render(<App />);
  await connect();
  await screen.findByText("Song");
  expect(screen.getByTestId("cover-placeholder")).toBeInTheDocument();
});

test("shows an empty state without a track and Play when idle", async () => {
  stubApi(["stop"], { ...maState, track: null, player: { ...maState.player, state: "idle" } });
  render(<App />);
  await connect();
  expect(await screen.findByText(/Nothing playing/)).toHaveTextContent("search");
  expect(screen.getByRole("button", { name: "Play" })).toBeInTheDocument();
});

test("privileges gate controls, volume, search and queue", async () => {
  stubApi(["stop", "queue_visibility"]);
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
});

test("forward and volume privileges show previous/next and volume", async () => {
  stubApi(["forward", "volume", "queuing"]);
  render(<App />);
  await connect();
  const controls = await screen.findByLabelText("Playback controls");
  expect(within(controls).getByRole("button", { name: "Next" })).toBeInTheDocument();
  expect(screen.getByLabelText("Player volume")).toBeInTheDocument();
  expect(screen.getByLabelText("Add to queue")).toBeInTheDocument();
  expect(screen.queryByLabelText("Queue")).not.toBeInTheDocument();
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

test("search adds results to the queue and queue tracks can be started", async () => {
  const fetchMock = stubApi(ALL);
  const base = fetchMock.getMockImplementation()!;
  fetchMock.mockImplementation(async (url: string, init?: RequestInit) => url.includes("/player/search")
    ? new Response(JSON.stringify({ tracks: [{ uri: "lib://t/1", title: "Found", artist: null }], albums: [], playlists: [] }))
    : base(url, init));
  render(<App />);
  await connect();
  fireEvent.change(await screen.findByLabelText("Find music to queue"), { target: { value: "x" } });
  fireEvent.click(screen.getByRole("button", { name: "Search" }));
  fireEvent.click(await screen.findByRole("button", { name: "Play next" }));
  await waitFor(() => expect(actions(fetchMock)).toContainEqual({ action: "add_to_queue", params: { uri: "lib://t/1", mode: "next" } }));
  fireEvent.click(within(screen.getByLabelText("Queue")).getByRole("button", { name: "Play" }));
  await waitFor(() => expect(actions(fetchMock)).toContainEqual({ action: "play_item", params: { queue_item_id: "a" } }));
});

test("a failed search shows an error", async () => {
  const fetchMock = stubApi(ALL);
  const base = fetchMock.getMockImplementation()!;
  fetchMock.mockImplementation(async (url: string, init?: RequestInit) => url.includes("/player/search")
    ? new Response("{}", { status: 500 }) : base(url, init));
  render(<App />);
  await connect();
  fireEvent.click(await screen.findByRole("button", { name: "Search" }));
  expect(await screen.findByText("Search failed. Please try again.")).toBeInTheDocument();
});

test("shows the no-session state when the session cannot be loaded", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 500 })));
  render(<App />);
  expect(await screen.findByRole("alert")).toHaveTextContent("invitation");
  expect(screen.queryByLabelText("Playback controls")).not.toBeInTheDocument();
});

test("shows a playback unavailable state", async () => {
  stubApi(["stop"], { ...maState, connection: { status: "unavailable", last_synced_at: null }, player: null, track: null });
  render(<App />);
  expect(await screen.findByText(/Playback unavailable/)).toBeInTheDocument();
});
