import { test, expect } from "@playwright/test";

for (const { languages, lang, loading, volume } of [
  { languages: ["fr-FR", "pl-PL", "en-GB"], lang: "pl", loading: "Wczytywanie odtwarzacza...", volume: "Głośność odtwarzacza" },
  { languages: ["en-GB", "pl-PL"], lang: "en", loading: "Loading player...", volume: "Player volume" },
  { languages: ["fr-FR"], lang: "en", loading: "Loading player...", volume: "Player volume" },
]) {
  test(`starts in ${lang} for browser languages ${languages.join(", ")}`, async ({ context, page, baseURL }) => {
    await context.addCookies([{ name: "gp_access", value: "e2e-player-volume-device-token", url: baseURL! }]);
    await page.addInitScript(tags => Object.defineProperty(navigator, "languages", { value: tags }), languages);
    let releaseSession!: () => void;
    const pendingSession = new Promise<void>(resolve => { releaseSession = resolve; });
    await page.route("**/api/v1/session", async route => { await pendingSession; await route.continue(); });
    try {
      await page.goto("/");
      await expect(page.getByText(loading, { exact: true })).toBeVisible();
      await expect(page.locator("html")).toHaveAttribute("lang", lang);
    } finally {
      releaseSession();
    }

    await expect(page.getByRole("slider", { name: volume })).toBeVisible();
  });
}

test("switches by keyboard and remembers Polish without overflowing on mobile", async ({ context, page, baseURL }) => {
  await context.addCookies([{ name: "gp_access", value: "e2e-full-device-token", url: baseURL! }]);
  await page.addInitScript(() => Object.defineProperty(navigator, "languages", { value: ["en-US"] }));
  await page.setViewportSize({ width: 320, height: 568 });
  await page.goto("/");
  const selector = page.getByRole("combobox");
  await selector.press("ArrowDown");
  await expect(page.locator("html")).toHaveAttribute("lang", "pl", { timeout: 1000 });
  await expect(page.getByRole("slider", { name: "Głośność odtwarzacza" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);

  await page.reload();
  await expect(selector).toHaveValue("pl");
  await selector.selectOption("en");
  await expect(page.getByRole("slider", { name: "Player volume" })).toBeVisible();
});

test("preserves Polish text through real HTTP search and live WebSocket updates", async ({ context, page, baseURL }) => {
  const query = "Zażółć gęślą jaźń + & %";
  const title = "Żółty liść";
  const artist = "Łąki Łan";
  const queuedTitle = "Gęślą przez Łódź";
  await context.addCookies([{ name: "gp_access", value: "e2e-full-device-token", url: baseURL! }]);
  await page.addInitScript(() => Object.defineProperty(navigator, "languages", { value: ["pl-PL"] }));

  const socketPromise = page.waitForEvent("websocket", socket => socket.url().endsWith("/api/v1/playback/ws"));
  await page.goto("/");
  const socket = await socketPromise;
  const search = page.getByRole("searchbox", { name: "Znajdź muzykę do dodania do kolejki" });
  await expect(page.getByRole("button", { name: "Odtwórz" })).toBeEnabled();
  await search.fill(query);
  await search.press("Enter");

  const results = page.getByRole("list", { name: "Wyniki wyszukiwania" });
  // The fake returns this result only if it receives the exact decoded search query.
  await expect(results.getByText(title, { exact: true })).toBeVisible();
  await expect(results.getByText(artist, { exact: true })).toBeVisible();
  await expect(search).toHaveValue(query);

  const queue = page.getByRole("region", { name: "Kolejka", exact: true });
  await expect(queue.getByText(queuedTitle, { exact: true })).not.toBeVisible();
  const [frame] = await Promise.all([
    socket.waitForEvent("framereceived", ({ payload }) => {
      if (typeof payload !== "string") return false;
      const message = JSON.parse(payload);
      return message.type === "state" && message.queue.some((item: { title: string }) => item.title === queuedTitle);
    }),
    results.getByRole("button", { name: "Dodaj", exact: true }).click(),
  ]);
  expect(JSON.parse(String(frame.payload)).queue).toEqual(expect.arrayContaining([
    expect.objectContaining({ title: queuedTitle, artist }),
  ]));
  await expect(queue.getByText(queuedTitle, { exact: true })).toBeVisible();
  await expect(queue.getByText(artist, { exact: true })).toBeVisible();
});

test("player page is not available without an access token", async ({ page }) => {
  const response = await page.goto("/");
  expect(response?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "GuestPlayer" })).toHaveCount(0);
});

test("invalid invitation is refused without a cookie", async ({ request }) => {
  const response = await request.post("/invitation", {
    data: { token: "not-a-real-token" },
    headers: { "X-Forwarded-Proto": "https", Origin: "https://127.0.0.1:8000" },
  });
  expect(response.status()).toBe(404);
  expect(response.headers()["set-cookie"]).toBeUndefined();
});

test("revoked device token cannot use the player API", async ({ request }) => {
  const response = await request.get("/api/v1/session", {
    headers: { Cookie: "gp_access=e2e-inactive-device-token" },
  });
  expect(response.status()).toBe(401);
});

const viewports = [
  { name: "320x568", width: 320, height: 568 },
  { name: "390x844", width: 390, height: 844 },
  { name: "landscape 844x390", width: 844, height: 390 },
];

const privilegeScenarios = [
  { token: "e2e-full-device-token", search: 1, queue: 1 },
  { token: "e2e-noqueuing-device-token", search: 0, queue: 1 },
  { token: "e2e-noqueuevis-device-token", search: 1, queue: 0 },
];

for (const scenario of privilegeScenarios) {
  test(`sections follow privileges for ${scenario.token}`, async ({ browser }) => {
    const context = await browser.newContext({ baseURL: "http://127.0.0.1:8000" });
    await context.addCookies([{ name: "gp_access", value: scenario.token, url: "http://127.0.0.1:8000" }]);
    const page = await context.newPage();
    await page.goto("/");
    await expect(page.getByLabel("Playback controls")).toBeVisible();
    await expect(page.getByLabel("Add to queue")).toHaveCount(scenario.search);
    await expect(page.getByLabel("Queue", { exact: true })).toHaveCount(scenario.queue);
    await context.close();
  });
}

for (const viewport of viewports) {
  test(`player fits ${viewport.name} without horizontal overflow`, async ({ browser }) => {
    const context = await browser.newContext({
      viewport: { width: viewport.width, height: viewport.height },
      baseURL: "http://127.0.0.1:8000",
    });
    await context.addCookies([{ name: "gp_access", value: "e2e-player-volume-device-token", url: "http://127.0.0.1:8000" }]);
    const page = await context.newPage();
    await page.goto("/");
    const volume = page.getByLabel("Player volume");
    await expect(volume).toBeVisible();
    await expect(volume).toBeInViewport();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);
    await expect(page.getByLabel("Add to queue")).toHaveCount(0);
    await expect(page.getByLabel("Queue", { exact: true })).toHaveCount(0);
    await context.close();
  });
}
