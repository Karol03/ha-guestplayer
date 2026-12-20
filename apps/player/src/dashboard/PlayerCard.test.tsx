import { act, fireEvent, waitFor, within } from "@testing-library/react";
import { POLL_MS, type Hass } from "./DashboardPlayer";
import { installedSlug, type PlayerCard } from "./PlayerCard";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
const slug = "2b3a5874_guestplayer";
const base = `${location.origin}/api/hassio_ingress/token-1/api/v1/dashboard`;

const initial = () => ({
  connection: { status: "connected", last_synced_at: null },
  player: { name: "Dom", available: true, state: "playing", volume: 20, muted: false },
  track: { title: "Now", artist: "Singer", album: null, duration: 200, position_seconds: 50 },
  queue: [
    { queue_item_id: "q1", position: 0, title: "First", artist: "A", marker: { color_id: 1, mark_id: 2 } },
    { queue_item_id: "q2", position: 1, title: "Second", artist: "B" },
  ],
});

function addon() {
  const reply = (body: unknown, status = 200) => ({ ok: status < 400, status, json: async () => body }) as Response;
  const server = { state: () => reply(initial()), action: () => reply({ applied: true, status: "ok" }) };
  const request = vi.fn(async (url: string, _init?: RequestInit) => {
    if (url.endsWith("/state")) return server.state();
    if (url.includes("/search?")) return reply({
      tracks: [{ result_id: "r1", can_queue: true, title: "Found", artist: "X", has_artwork: true, artwork_source: "spotify" }],
      artists: [], albums: [], playlists: [],
    });
    return server.action();
  });
  vi.stubGlobal("fetch", request);
  const callWS = vi.fn(async ({ type }: { type: string }) => type === "supervisor/ingress/info"
    ? { slug, ingress_url: "/api/hassio_ingress/token-1//admin/" } : { session: "session1" });
  const hass = { connected: true, language: "pl", user: { id: "owner" }, callWS } as unknown as Hass;
  const to = (path: string) => request.mock.calls.filter(([url]) => url === base + path);
  const actions = () => to("/actions").map(([, init]) => JSON.parse(String(init?.body)));
  const sessions = () => callWS.mock.calls.filter(([message]) => message.type === "supervisor/ingress/session").length;
  return { server, reply, request, callWS, hass, to, actions, sessions };
}

let card: PlayerCard;
async function mount(hass: Hass) {
  card = document.createElement("guestplayer-player-card") as PlayerCard;
  card.setConfig({ addon_slug: slug });
  card.hass = hass;
  await act(async () => { document.body.append(card); });
  return within(card.shadowRoot!.querySelector("ha-card") as HTMLElement);
}

const realFetch = globalThis.fetch;
afterEach(async () => {
  await act(async () => { card?.remove(); });
  vi.useRealTimers();
  globalThis.fetch = realFetch;
});

test.each([{}, { addon_slug: "" }, { addon_slug: "../x" }, { entity: "media_player.x" }])(
  "rejects the configuration %j", config => {
    const element = document.createElement("guestplayer-player-card") as PlayerCard;
    expect(() => element.setConfig(config)).toThrow("addon_slug");
  });

test("shows the guest player's sections in order, with the guests' marks", async () => {
  const ui = await mount(addon().hass);
  expect(ui.getByRole("heading", { name: "Now" })).toBeInTheDocument();
  expect(ui.getAllByRole("region").map(region => region.getAttribute("aria-label")))
    .toEqual(["Teraz odtwarzane", "Postęp odtwarzania", "Dodaj do kolejki", "Kolejka"]);
  const [first, second] = ui.getAllByRole("listitem");
  expect(first.querySelector(".user-mark")).not.toBeNull();
  expect(second.querySelector(".user-mark")).toBeNull();
});

test.each([
  ["Wstrzymaj", { action: "pause", params: {} }],
  ["Następny utwór", { action: "next", params: {} }],
  ["Wycisz", { action: "mute", params: { muted: true } }],
  ["Wyczyść kolejkę", { action: "clear_queue", params: {} }],
])("%s is sent to the add-on with the CSRF header", async (name, body) => {
  const { hass, to, actions } = addon();
  const ui = await mount(hass);
  await act(async () => {
    fireEvent.click(ui.getByRole("button", { name }));
    fireEvent.click(ui.getByRole("button", { name })); // ignored: right after the first one
  });
  expect(actions()).toEqual([body]);
  expect(to("/actions")[0][1]?.headers).toMatchObject({ "X-GuestPlayer-CSRF": "1" });
});

test("search shows the source stain, loads artwork through ingress and queues the result", async () => {
  const { hass, actions } = addon();
  const ui = await mount(hass);
  const input = ui.getByRole("searchbox");
  fireEvent.change(input, { target: { value: "a b&c" } });
  await act(async () => { fireEvent.submit(input.closest("form")!); });
  const found = (await ui.findByText("Found")).closest("li")!;
  const image = found.querySelector("img")!;
  expect(image.src).toBe(`${base}/search-artwork/r1`);
  await act(async () => { fireEvent.load(image); });
  expect(found.querySelector(".search-artwork-stain path")).toHaveAttribute("fill", "#246B42");
  await act(async () => { fireEvent.click(within(found).getByRole("button", { name: "Dodaj" })); });
  expect(actions()).toEqual([{ action: "add_to_queue", params: { result_id: "r1", mode: "end" } }]);
});

test("keyboard reordering sends the new position", async () => {
  const { hass, actions } = addon();
  const ui = await mount(hass);
  await act(async () => {
    fireEvent.keyDown(ui.getByRole("button", { name: "Zmień pozycję utworu Second" }), { key: "ArrowUp" });
  });
  expect(actions()).toEqual([{ action: "move_item", params: { queue_item_id: "q2", new_position: 0 } }]);
});

test("a refused playlist says why", async () => {
  const { hass, server, reply } = addon();
  const ui = await mount(hass);
  server.action = () => reply({ applied: false, status: "queue_add_limit" });
  await act(async () => { fireEvent.click(ui.getByRole("button", { name: "Następny utwór" })); });
  expect(ui.getByRole("alert")).toHaveTextContent("najwyżej 20");
});

test("an expired ingress session is renewed without the user noticing", async () => {
  const { hass, server, reply, sessions, to } = addon();
  let expired = true;
  server.state = () => expired ? (expired = false, reply({}, 401)) : reply(initial());
  const ui = await mount(hass);
  expect(ui.getByRole("heading", { name: "Now" })).toBeInTheDocument();
  expect(ui.queryByRole("status")).toBeNull();
  expect(sessions()).toBe(2);
  expect(to("/state")).toHaveLength(2);
});

test("a user without access sees why and the card stops asking", async () => {
  vi.useFakeTimers();
  const { hass, server, reply, to } = addon();
  server.state = () => reply({}, 403);
  const ui = await mount(hass);
  expect(ui.getByRole("alert")).toHaveTextContent("Nie masz dostępu");
  await act(async () => { await vi.advanceTimersByTimeAsync(10 * POLL_MS); });
  expect(to("/state")).toHaveLength(1);
});

test("a stopped add-on disables the controls until it answers again", async () => {
  vi.useFakeTimers();
  const { hass, server, reply } = addon();
  const ui = await mount(hass);
  server.state = () => reply({}, 502);
  await act(async () => { await vi.advanceTimersByTimeAsync(POLL_MS); });
  expect(ui.getByRole("status")).toHaveTextContent(/Brak połączenia z dodatkiem.*\(HTTP 502\)/);
  expect(ui.getByRole("button", { name: "Wstrzymaj" })).toBeDisabled();
  server.state = () => reply(initial());
  await act(async () => { await vi.advanceTimersByTimeAsync(2 * POLL_MS); });
  expect(ui.queryByRole("status")).toBeNull();
  expect(ui.getByRole("button", { name: "Wstrzymaj" })).toBeEnabled();
});

test("polls only while the dashboard is visible and the card is on it", async () => {
  vi.useFakeTimers();
  const { hass, to } = addon();
  await mount(hass);
  await act(async () => { await vi.advanceTimersByTimeAsync(POLL_MS); });
  expect(to("/state")).toHaveLength(2);
  const hidden = vi.spyOn(document, "hidden", "get").mockReturnValue(true);
  await act(async () => { await vi.advanceTimersByTimeAsync(5 * POLL_MS); });
  expect(to("/state")).toHaveLength(3);
  hidden.mockRestore();
  await act(async () => { document.dispatchEvent(new Event("visibilitychange")); });
  expect(to("/state")).toHaveLength(4);
  await act(async () => { card.remove(); });
  await vi.advanceTimersByTimeAsync(5 * POLL_MS);
  expect(to("/state")).toHaveLength(4);
});

test("unrelated Home Assistant updates cause no requests; a new user gets a new session", async () => {
  const { hass, sessions, to } = addon();
  await mount(hass);
  await act(async () => { card.hass = { ...hass }; });
  expect(to("/state")).toHaveLength(1);
  await act(async () => { card.hass = { ...hass, user: { id: "other" } }; });
  await waitFor(() => expect(sessions()).toBe(2));
});

test("the script's address names the add-on that installed it", () => {
  const url = "https://ha.test/local/guestplayer/guestplayer-player-card.js";
  expect(installedSlug(`${url}?addon=${slug}&v=1`)).toBe(slug);
  expect(installedSlug(url)).toBeUndefined();
  expect(installedSlug(`${url}?addon=../x`)).toBeUndefined();
});

test("suggests the installed add-on's slug", () => {
  const { getStubConfig } = customElements.get("guestplayer-player-card") as unknown as typeof PlayerCard;
  expect(getStubConfig({ panels: { lovelace: {}, [slug]: {} } } as unknown as Hass)).toEqual({ addon_slug: slug });
});
