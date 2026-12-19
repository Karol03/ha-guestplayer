import { test, expect } from "@playwright/test";

const deviceToken = (label: string) => label.padEnd(86, "A");

for (const { languages, lang, loading, volume } of [
  { languages: ["fr-FR", "pl-PL", "en-GB"], lang: "pl", loading: "Wczytywanie odtwarzacza...", volume: "Głośność odtwarzacza" },
  { languages: ["en-GB", "pl-PL"], lang: "en", loading: "Loading player...", volume: "Player volume" },
  { languages: ["fr-FR"], lang: "en", loading: "Loading player...", volume: "Player volume" },
]) {
  test(`starts in ${lang} for browser languages ${languages.join(", ")}`, async ({ context, page, baseURL }) => {
    await context.addCookies([{ name: "gp_access", value: deviceToken("e2e-player-volume-device-token"), url: baseURL! }]);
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

test("ignores a saved language on load and reload without overflowing on mobile", async ({ context, page, baseURL }) => {
  await context.addCookies([{ name: "gp_access", value: deviceToken("e2e-full-device-token"), url: baseURL! }]);
  await page.addInitScript(() => Object.defineProperty(navigator, "languages", { value: ["pl-PL"] }));
  await page.route("**/locale-test-setup", route => route.fulfill({ contentType: "text/html", body: "" }));
  await page.goto("/locale-test-setup");
  await page.evaluate(() => localStorage.setItem("guestplayer.locale", "en"));
  await page.setViewportSize({ width: 320, height: 568 });
  await page.goto("/");
  await expect(page.locator("html")).toHaveAttribute("lang", "pl");
  await expect(page.getByRole("slider", { name: "Głośność odtwarzacza" })).toBeVisible();
  await expect(page.getByRole("combobox")).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);

  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("lang", "pl");
  await expect(page.getByRole("slider", { name: "Głośność odtwarzacza" })).toBeVisible();
  await expect(page.getByRole("combobox")).toHaveCount(0);
  expect(await page.evaluate(() => localStorage.getItem("guestplayer.locale"))).toBe("en");
});

test("preserves Polish text through real HTTP search and live WebSocket updates", async ({ context, page, baseURL }) => {
  const query = "Zażółć gęślą jaźń + & %";
  const title = "Żółty liść";
  const artist = "Łąki Łan";
  const queuedTitle = "Gęślą przez Łódź";
  await context.addCookies([{ name: "gp_access", value: deviceToken("e2e-full-device-token"), url: baseURL! }]);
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
  const mark = queue.getByRole("listitem").filter({ hasText: queuedTitle }).locator("svg.user-mark");
  await expect(mark).toBeVisible();
  await expect(mark).toHaveCSS("width", "32px");
  await expect(mark).toHaveCSS("height", "24px");
  await expect(mark.locator("path")).toHaveCSS("fill", "none");
});

test("categorizes real search results and adds a playlist without another search", async ({ context, page, baseURL }) => {
  await context.addCookies([{ name: "gp_access", value: deviceToken("e2e-noqueuevis-device-token"), url: baseURL! }]);
  await page.addInitScript(() => Object.defineProperty(navigator, "languages", { value: ["en-US"] }));
  await page.setViewportSize({ width: 320, height: 568 });
  const searches: string[] = [];
  page.on("request", request => {
    if (new URL(request.url()).pathname === "/api/v1/player/search") searches.push(request.url());
  });
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Play", exact: true })).toBeEnabled();
  const search = page.getByRole("searchbox");
  await search.fill("mixed search");
  const [searchResponse] = await Promise.all([
    page.waitForResponse(item => new URL(item.url()).pathname === "/api/v1/player/search"),
    search.press("Enter"),
  ]);
  const [playlist] = (await searchResponse.json()).playlists;

  await expect(page.getByRole("tab", { name: "Songs", selected: true })).toBeVisible();
  await expect(page.getByRole("tabpanel", { name: "Songs" }).getByText("Shared Name")).toBeVisible();
  await page.getByRole("tab", { name: "Songs" }).press("ArrowRight");
  const artists = page.getByRole("tabpanel", { name: "Artists" });
  await expect(artists.getByText("Shared Name")).toBeVisible();
  await expect(artists.getByRole("button")).toHaveCount(0);
  await page.getByRole("tab", { name: "Playlists" }).click();
  const playlists = page.getByRole("tabpanel", { name: "Playlists" });
  await expect(playlists.getByText("Guest Mix")).toBeVisible();
  await expect(page.getByText("Standalone Album")).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);

  const [response] = await Promise.all([
    page.waitForResponse(item => new URL(item.url()).pathname === "/api/v1/player/actions"),
    playlists.getByRole("button", { name: "Add" }).click(),
  ]);
  expect(response.request().postDataJSON()).toEqual({
    action: "add_to_queue", params: { result_id: playlist.result_id, mode: "end" },
  });
  expect(await response.json()).toMatchObject({ applied: true });
  expect(searches).toHaveLength(1);

  await page.reload();
  await expect(page.getByRole("button", { name: "Play", exact: true })).toBeEnabled();
  await search.fill("mixed search");
  await search.press("Enter");
  await expect(page.getByRole("tab", { name: "Songs", selected: true })).toBeVisible();
});

for (const width of [320, 1024]) {
  test(`keeps artwork in the leading search slot at ${width}px`, async ({ context, page, baseURL }) => {
    await context.addCookies([{ name: "gp_access", value: deviceToken("e2e-artwork-queue-device-token"), url: baseURL! }]);
    await page.setViewportSize({ width, height: 768 });
    let releaseArtwork!: () => void;
    const pendingArt = new Promise<void>(resolve => { releaseArtwork = resolve; });
    await page.route("**/api/v1/player/search-artwork/*", async route => {
      await pendingArt;
      await route.continue();
    });
    await page.goto("/");
    await expect(page.getByRole("button", { name: "Play", exact: true })).toBeEnabled();
    const search = page.getByRole("searchbox");
    const results = page.getByRole("list", { name: "Search results" });
    try {
      await search.fill("artwork search");
      await search.press("Enter");
      const row = results.getByRole("listitem").filter({ hasText: "Shared Artwork" }).first();
      const slot = row.locator(".search-artwork");
      const vinyl = slot.locator("svg");
      const image = slot.locator("img");
      const stain = row.locator(".search-artwork-stain");
      await expect(vinyl).toBeVisible();
      await expect(image).toBeHidden();
      await expect(stain).toHaveCount(0);
      await expect(results.getByRole("listitem").filter({ hasText: "Missing Artwork" }).locator(".search-artwork svg")).toBeVisible();
      await page.evaluate(async () => { await document.fonts.ready; });
      await row.scrollIntoViewIfNeeded();
      const prior = await slot.boundingBox();
      const text = await row.getByText("Shared Artwork").boundingBox();
      expect(prior!.width).toBe(40);
      expect(prior!.x + prior!.width).toBeLessThan(text!.x);
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
      if (width === 320) {
        const [action] = await Promise.all([
          page.waitForResponse(item => new URL(item.url()).pathname === "/api/v1/player/actions"),
          row.getByRole("button", { name: "Add" }).click(),
        ]);
        expect(await action.json()).toMatchObject({ applied: true });
        await expect(page.getByRole("region", { name: "Queue", exact: true })
          .getByText("Shared Artwork", { exact: true })).toBeVisible();
        await expect(vinyl).toBeVisible();
      }
      const pendingRow = await row.boundingBox();
      releaseArtwork();
      await expect(image).toBeVisible();
      await expect(stain).toBeVisible();
      expect(await slot.boundingBox()).toEqual(prior);
      expect(await row.boundingBox()).toEqual(pendingRow);
      await expect(vinyl).toHaveCount(0);
      for (const category of ["Artists", "Playlists"]) {
        await page.getByRole("tab", { name: category }).click();
        await expect(results.locator(".search-artwork img")).toBeVisible();
      }
      for (const name of ["Queue", "Now playing"]) {
        const region = page.getByRole("region", { name, exact: true });
        await expect(region).toBeVisible();
        await expect(region.locator(".search-artwork, .search-artwork-stain, img")).toHaveCount(0);
      }
    } finally {
      releaseArtwork();
    }
  });
}

test("paints provider colors outside opaque artwork within the scrollable search list", async ({ context, page, baseURL }) => {
  await context.addCookies([{ name: "gp_access", value: deviceToken("e2e-artwork-queue-device-token"), url: baseURL! }]);
  await page.setViewportSize({ width: 320, height: 768 });
  // Keep the search response real, but avoid coupling pixel assertions to upstream fetch timing.
  const redPixel = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC", "base64");
  await page.route("**/api/v1/player/search-artwork/*", route => route.fulfill({
    contentType: "image/png", body: redPixel,
  }));
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Play", exact: true })).toBeEnabled();
  const search = page.getByRole("searchbox");
  await search.fill("provider artwork");
  await search.press("Enter");
  const list = page.getByRole("list", { name: "Search results" });
  const rows = list.getByRole("listitem");
  const fill = (index: number) => rows.nth(index).locator(".search-artwork-stain path");
  await expect(fill(0)).toHaveCSS("fill", "rgb(36, 107, 66)");
  await expect(fill(1)).toHaveCSS("fill", "rgb(146, 31, 34)");
  await expect(fill(2)).toHaveCSS("fill", "rgb(36, 107, 66)");
  await expect(fill(3)).toHaveCSS("fill", "rgb(67, 93, 120)");
  await expect(fill(4)).toHaveCSS("fill", "rgb(140, 129, 113)");
  await expect(rows.last().locator(".search-artwork-stain")).toHaveCount(0);
  expect(await list.evaluate(node => node.scrollHeight > node.clientHeight)).toBe(true);

  const row = rows.first();
  const image = row.locator(".search-artwork img");
  const stain = row.locator(".search-artwork-stain");
  const box = (await stain.boundingBox())!;
  const listBox = (await list.boundingBox())!;
  const rowBox = (await row.boundingBox())!;
  const titleBox = (await row.getByText("Shared Provider Title").boundingBox())!;
  expect(box.x).toBeGreaterThanOrEqual(listBox.x);
  expect(box.y).toBeGreaterThanOrEqual(rowBox.y);
  expect(box.y + box.height).toBeLessThanOrEqual(rowBox.y + rowBox.height);
  expect(box.x + box.width).toBeLessThanOrEqual(titleBox.x);
  expect(box.width).toBeGreaterThan((await image.boundingBox())!.width);

  const pixelData = await row.locator(".search-artwork-slot").screenshot();
  const painted = await page.evaluate(async bytes => {
    const bitmap = await createImageBitmap(new Blob([new Uint8Array(bytes)], { type: "image/png" }));
    const canvas = new OffscreenCanvas(bitmap.width, bitmap.height);
    const ctx = canvas.getContext("2d")!;
    ctx.drawImage(bitmap, 0, 0);
    const halfImage = bitmap.width * 20 / 68;
    const edge = Math.floor(bitmap.width / 2 - halfImage);
    const outside = ctx.getImageData(0, 0, edge, bitmap.height).data;
    const center = ctx.getImageData(bitmap.width / 2, bitmap.height / 2, 1, 1).data;
    return {
      hasStain: outside.some((value, i) => i % 4 === 0 && value === 36 && outside[i + 1] === 107 && outside[i + 2] === 66),
      center: [...center],
    };
  }, [...pixelData]);
  expect(painted).toEqual({ hasStain: true, center: [255, 0, 0, 255] });

  await page.getByRole("tab", { name: "Artists" }).click();
  await expect(fill(0)).toHaveCSS("fill", "rgb(184, 84, 89)");
  await page.getByRole("tab", { name: "Playlists" }).click();
  await expect(fill(0)).toHaveCSS("fill", "rgb(36, 36, 36)");
});

test("search-only guests can see artwork without queue controls", async ({ context, page, baseURL }) => {
  await context.addCookies([{ name: "gp_access", value: deviceToken("e2e-search-only-device-token"), url: baseURL! }]);
  let releaseArtwork!: () => void;
  const pendingArt = new Promise<void>(resolve => { releaseArtwork = resolve; });
  await page.route("**/api/v1/player/search-artwork/*", async route => {
    await pendingArt;
    await route.continue();
  });
  await page.goto("/");
  const search = page.getByRole("searchbox");
  await expect(search).toBeEditable();
  try {
    await search.fill("artwork errors");
    await search.press("Enter");
    const failed = page.getByRole("listitem").filter({ hasText: "invalid-raster" });
    await expect(failed.locator(".search-artwork svg")).toBeVisible();
    await page.evaluate(async () => { await document.fonts.ready; });
    const pendingRow = await failed.boundingBox();
    releaseArtwork();
    await expect(failed.locator("img")).toHaveCount(0);
    await expect(failed.locator(".search-artwork-stain")).toHaveCount(0);
    expect(await failed.boundingBox()).toEqual(pendingRow);
    const delayed = page.getByRole("listitem").filter({ hasText: "delayed" });
    await expect(delayed.locator(".search-artwork img")).toBeVisible();
    await expect(page.getByRole("button", { name: "Add", exact: true })).toHaveCount(0);
  } finally {
    releaseArtwork();
  }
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
    headers: { Cookie: `gp_access=${deviceToken("e2e-inactive-device-token")}` },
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
    await context.addCookies([{ name: "gp_access", value: deviceToken(scenario.token), url: "http://127.0.0.1:8000" }]);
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
    await context.addCookies([{ name: "gp_access", value: deviceToken("e2e-player-volume-device-token"), url: "http://127.0.0.1:8000" }]);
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
