// @vitest-environment-options {"url": "https://ha.example.test/lovelace"}
import { afterEach, expect, it, vi } from "vitest";
import { getByRole, waitFor } from "@testing-library/dom";
import * as qr from "../services/invitationQr";
import type { FastInvitationCard } from "./FastInvitationCard";
import type { DashboardHass } from "./ingressClient";
import "./FastInvitationCard";

const slug = "local_guestplayer";
const ingress = "/api/hassio_ingress/fake-ingress";
const session = "fake-session";
const user = { id: "operator-1", is_admin: true };
const legacyInfo = { type: "supervisor/api", endpoint: `/addons/${slug}/info`, method: "get" };
const legacySession = { type: "supervisor/api", endpoint: "/ingress/session", method: "post" };
const expires = "2026-12-18T11:00:00Z";
const link = (token: string) => `https://guest.example.test/invitation#token=${token}`;
const success = (token: string) => new Response(JSON.stringify({
  public_url: "https://guest.example.test",
  token,
  invitation: { end_at: expires },
}), { status: 200 });

function setup() {
  const callWS = vi.fn<DashboardHass["callWS"]>(async ({ type }) =>
    type === "supervisor/ingress/info" ? { slug, ingress_url: `${ingress}//admin/` } : { session });
  const request = vi.fn<typeof fetch>().mockResolvedValue(success("fake-first"));
  vi.stubGlobal("fetch", request);
  const hass = { user, connected: true, callWS };
  const card = document.createElement("guestplayer-fast-invitation") as FastInvitationCard;
  card.setConfig({ addon_slug: slug });
  card.hass = hass;
  document.body.append(card);
  const root = card.shadowRoot! as unknown as HTMLElement;
  const button = () => getByRole(root, "button", { name: "Generate guest invitation" }) as HTMLButtonElement;
  const textbox = () => root.querySelector("input");
  return { card, root, hass, callWS, request, button, textbox };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

afterEach(() => {
  document.body.replaceChildren();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it("creates only on a click and presents the current invitation through a fresh same-origin session", async () => {
  const cookie = vi.spyOn(document, "cookie", "set").mockImplementation(() => {});
  const store = vi.spyOn(Storage.prototype, "setItem");
  const { root, callWS, request, button, textbox } = setup();
  expect(callWS).not.toHaveBeenCalled();
  expect(request).not.toHaveBeenCalled();

  button().click();
  expect(button().disabled).toBe(true);
  button().click();
  await waitFor(() => expect(!!root.querySelector("img")).toBe(true));

  expect(callWS.mock.calls.flat()).toEqual([
    { type: "supervisor/ingress/info", slug },
    { type: "supervisor/ingress/session", slug },
  ]);
  expect(cookie.mock.calls[0]?.[0] === `ingress_session=${session};Path=/api/hassio_ingress/;SameSite=Strict;Secure`).toBe(true);
  expect(request).toHaveBeenCalledTimes(1);
  expect(cookie.mock.invocationCallOrder[0]).toBeLessThan(request.mock.invocationCallOrder[0]);
  expect(request).toHaveBeenCalledWith(`${location.origin}${ingress}/api/v1/admin/invitations/fast`, expect.objectContaining({
    method: "POST",
    mode: "same-origin",
    credentials: "same-origin",
    redirect: "error",
    headers: {
      "Content-Type": "application/json",
      "X-GuestPlayer-CSRF": "1",
      "X-GuestPlayer-Expected-User": user.id,
    },
    body: "{}",
  }));
  expect(textbox()?.value === link("fake-first")).toBe(true);
  expect((getByRole(root, "textbox", { name: "Invitation link" }) as HTMLInputElement).readOnly).toBe(true);
  expect(root.querySelector("img")?.alt).toMatch(/invitation QR/i);
  expect(root.querySelector("time")?.dateTime).toBe(expires);
  expect(root.textContent).toMatch(/anyone who sees/i);
  expect(store).not.toHaveBeenCalled();
});

it("keeps the fresh link if the browser cannot display the QR image", async () => {
  const { root, button, textbox } = setup();
  button().click();
  await waitFor(() => expect(!!root.querySelector("img")).toBe(true));
  root.querySelector("img")!.dispatchEvent(new Event("error"));
  expect(!!root.querySelector("img")).toBe(false);
  expect(textbox()?.value === link("fake-first")).toBe(true);
  expect(getByRole(root, "status").textContent).toMatch(/could not render.*copy/i);
});

it("lets GuestPlayer authorize a signed-in non-admin and clears the result on role change", async () => {
  const { card, hass, button, textbox, request } = setup();
  card.hass = { ...hass, user: { ...user, is_admin: false } };
  expect(button().disabled).toBe(false);
  button().click();
  await waitFor(() => expect(textbox()?.value).toBe(link("fake-first")));
  expect(request).toHaveBeenCalledTimes(1);
  card.hass = hass;
  expect(textbox()).toBeNull();
});

it("creates one invitation for a signed-in user on the legacy Home Assistant ingress protocol", async () => {
  const cookie = vi.spyOn(document, "cookie", "set").mockImplementation(() => {});
  const { card, hass, callWS, request, button, textbox } = setup();
  card.hass = { ...hass, user: { ...user, is_admin: false } };
  callWS.mockRejectedValueOnce({ code: "unknown_command" })
    .mockResolvedValueOnce({ slug, ingress_url: `${ingress}/admin/` })
    .mockRejectedValueOnce({ code: "unknown_command" })
    .mockResolvedValueOnce({ session });

  button().click();
  await waitFor(() => expect(textbox()?.value).toBe(link("fake-first")));
  expect(callWS.mock.calls.flat()).toEqual([
    { type: "supervisor/ingress/info", slug },
    legacyInfo,
    { type: "supervisor/ingress/session", slug },
    legacySession,
  ]);
  expect(cookie).toHaveBeenCalledTimes(1);
  expect(cookie).toHaveBeenCalledWith(`ingress_session=${session};Path=/api/hassio_ingress/;SameSite=Strict;Secure`);
  expect(request).toHaveBeenCalledTimes(1);
  expect(cookie.mock.invocationCallOrder[0]).toBeLessThan(request.mock.invocationCallOrder[0]);
  expect(request).toHaveBeenCalledWith(`${location.origin}${ingress}/api/v1/admin/invitations/fast`, expect.objectContaining({
    method: "POST",
    headers: expect.objectContaining({ "X-GuestPlayer-Expected-User": user.id }),
  }));
});

it("uses the underlying authenticated connection when Home Assistant logs callWS responses", async () => {
  const { card, hass, callWS, request, button } = setup();
  const sendMessagePromise = vi.fn(callWS.getMockImplementation()!);
  card.hass = { ...hass, debugConnection: true, connection: { sendMessagePromise } };
  button().click();
  await waitFor(() => expect(request).toHaveBeenCalledTimes(1));
  expect(callWS).not.toHaveBeenCalled();
  expect(sendMessagePromise.mock.calls.flat()).toEqual([
    { type: "supervisor/ingress/info", slug },
    { type: "supervisor/ingress/session", slug },
  ]);
});

it.each([
  { slug, ingress_url: `https://other.example.test${ingress}` },
  { slug, ingress_url: `//ha.example.test${ingress}` },
  { slug, ingress_url: `${ingress}/%2e%2e` },
  { slug, ingress_url: `${ingress}?extra` },
  { slug: "local_other", ingress_url: ingress },
])("refuses an unsafe or mismatching ingress base (%#)", async (info) => {
  const { root, callWS, request, button } = setup();
  callWS.mockResolvedValueOnce(info);
  button().click();
  await waitFor(() => expect(getByRole(root, "status").textContent).toMatch(/check the add-on/i));
  expect(callWS).toHaveBeenCalledTimes(1);
  expect(request).not.toHaveBeenCalled();
});

it.each([
  ["unauthorized", /access denied/i],
  ["unknown_error", /check the add-on/i],
] as const)("does not POST when a fresh ingress session fails (%s)", async (code, message) => {
  const cookie = vi.spyOn(document, "cookie", "set").mockImplementation(() => {});
  const { root, callWS, request, button } = setup();
  callWS.mockResolvedValueOnce({ slug, ingress_url: ingress }).mockRejectedValueOnce({ code });
  button().click();
  await waitFor(() => expect(getByRole(root, "status").textContent).toMatch(message));
  expect(callWS).toHaveBeenCalledTimes(2);
  expect(cookie).not.toHaveBeenCalled();
  expect(request).not.toHaveBeenCalled();
});

it("does not create an invitation when the legacy session is denied", async () => {
  const cookie = vi.spyOn(document, "cookie", "set").mockImplementation(() => {});
  const { root, callWS, request, button } = setup();
  callWS.mockResolvedValueOnce({ slug, ingress_url: ingress })
    .mockRejectedValueOnce({ code: "unknown_command" })
    .mockRejectedValueOnce({ code: "unauthorized" });
  button().click();
  await waitFor(() => expect(getByRole(root, "status").textContent).toMatch(/access denied/i));
  expect(callWS.mock.calls.flat()).toEqual([
    { type: "supervisor/ingress/info", slug },
    { type: "supervisor/ingress/session", slug },
    legacySession,
  ]);
  expect(cookie).not.toHaveBeenCalled();
  expect(request).not.toHaveBeenCalled();
});

it("clears the previous result on a fresh click and never replays an ambiguous POST", async () => {
  const { root, button, request, callWS, textbox } = setup();
  button().click();
  await waitFor(() => expect(!!root.querySelector("img")).toBe(true));

  request.mockRejectedValueOnce(new TypeError("disconnected"));
  button().click();
  expect(textbox()).toBeNull();
  expect(!!root.querySelector("img")).toBe(false);
  await waitFor(() => expect(getByRole(root, "status").textContent).toMatch(/could not confirm/i));
  expect(request).toHaveBeenCalledTimes(2);
  expect(callWS.mock.calls.filter(([message]) => message.type === "supervisor/ingress/session")).toHaveLength(2);
});

it("reports the group limit without retaining an earlier link or QR", async () => {
  const { root, button, textbox, request } = setup();
  button().click();
  await waitFor(() => expect(textbox()?.value).toBe(link("fake-first")));
  await waitFor(() => expect(button().disabled).toBe(false));
  request.mockResolvedValueOnce(new Response(JSON.stringify({
    error: { code: "invitation_group_limit" },
  }), { status: 409 }));
  button().click();
  await waitFor(() => expect(getByRole(root, "status").textContent).toMatch(/16 invitation groups/i));
  expect(textbox()).toBeNull();
  expect(root.querySelector("img")).toBeNull();
});

it("renders exactly the new link and retains it when QR rendering rejects", async () => {
  const render = vi.spyOn(qr, "renderInvitationQr");
  const { root, button, textbox, request } = setup();
  button().click();
  await waitFor(() => expect(!!root.querySelector("img")).toBe(true));

  request.mockResolvedValueOnce(success("fake-second"));
  render.mockRejectedValueOnce(new Error("render failed"));
  button().click();
  await waitFor(() => expect(getByRole(root, "status").textContent).toMatch(/could not render.*copy/i));
  expect(textbox()?.value === link("fake-second")).toBe(true);
  expect(render.mock.lastCall?.[0] === textbox()?.value).toBe(true);
  expect(!!root.querySelector("img")).toBe(false);
});

it("aborts an in-flight POST when the Home Assistant user changes and ignores its late response", async () => {
  const response = deferred<Response>();
  const { card, hass, root, button, textbox, request } = setup();
  request.mockReturnValueOnce(response.promise);
  button().click();
  await waitFor(() => expect(request).toHaveBeenCalledTimes(1));
  card.hass = { ...hass, user: { ...user, id: "operator-2" } };
  expect(request.mock.lastCall?.[1]?.signal?.aborted).toBe(true);
  response.resolve(success("fake-stale"));
  await new Promise((resolve) => setTimeout(resolve, 0));
  expect(textbox()).toBeNull();
  expect(!!root.querySelector("img")).toBe(false);
  expect(button().disabled).toBe(false);
  expect(request).toHaveBeenCalledTimes(1);
});

it("does not apply an ingress session returned after the operator has logged out", async () => {
  const cookie = vi.spyOn(document, "cookie", "set").mockImplementation(() => {});
  const pending = deferred<unknown>();
  const { callWS, request, button } = setup();
  callWS.mockResolvedValueOnce({ slug, ingress_url: ingress }).mockReturnValueOnce(pending.promise);
  button().click();
  await waitFor(() => expect(callWS).toHaveBeenCalledTimes(2));
  window.dispatchEvent(new Event("hass-logout"));
  pending.resolve({ session });
  await new Promise((resolve) => setTimeout(resolve, 0));
  expect(cookie).not.toHaveBeenCalled();
  expect(request).not.toHaveBeenCalled();
});

it.each(["disconnect", "logout", "session loss"] as const)(
  "clears the current link and ignores late QR completion on %s",
  async (event) => {
    const image = deferred<string>();
    vi.spyOn(qr, "renderInvitationQr").mockReturnValueOnce(image.promise);
    const { card, hass, root, button, textbox } = setup();
    button().click();
    await waitFor(() => expect(!!textbox()).toBe(true));

    if (event === "disconnect") card.remove();
    if (event === "logout") window.dispatchEvent(new Event("hass-logout"));
    if (event === "session loss") card.hass = { ...hass, connected: false };
    expect(textbox()).toBeNull();
    image.resolve("data:image/png;base64,ZmFrZQ==");
    await image.promise;
    expect(!!root.querySelector("img")).toBe(false);
    expect(root.textContent).not.toMatch(/invitation created/i);
  },
);
