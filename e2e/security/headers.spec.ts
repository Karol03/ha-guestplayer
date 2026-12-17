import { expect, test, type APIRequestContext, type BrowserContext } from "@playwright/test";
import { ADMIN_URL } from "../urls";

const publicOrigin = "https://127.0.0.1:8000";

async function createInvitation(request: APIRequestContext): Promise<string> {
  const response = await request.post(`${ADMIN_URL}/api/v1/admin/invitations`, {
    headers: {
      "X-HA-Verified-User": "admin",
      "X-HA-Verified-Source": "supervisor",
      "X-HA-Verified-Groups": "system-admin",
      "X-GuestPlayer-CSRF": "1",
    },
    data: {
      start_at: new Date(Date.now() - 60000).toISOString(),
      end_at: new Date(Date.now() + 600000).toISOString(),
      usage_limit: 1,
      privileges: ["volume"],
    },
  });
  expect(response.ok()).toBeTruthy();
  return (await response.json()).token;
}

async function authorizePlayer(request: APIRequestContext, context: BrowserContext, baseURL: string) {
  const token = await createInvitation(request);
  const response = await request.post("/invitation", {
    headers: { Origin: publicOrigin, "X-Forwarded-Proto": "https" },
    data: { token },
  });
  expect(response.status()).toBe(204);
  const [name, value] = response.headers()["set-cookie"].split(";")[0].split("=");
  await context.addCookies([{ name, value, url: baseURL }]);
}

test("the built player loads its assets, styles and WebSocket under CSP", async ({ request, context, page, baseURL }) => {
  await authorizePlayer(request, context, baseURL!);
  const script = page.waitForResponse(response => /\.js$/.test(response.url()));
  const stylesheet = page.waitForResponse(response => /\.css$/.test(response.url()));
  const playback = page.waitForEvent("websocket", socket => socket.url().endsWith("/api/v1/playback/ws"));
  expect((await page.goto("/"))?.status()).toBe(200);

  await playback;
  const volume = page.getByRole("slider", { name: "Player volume" });
  await expect(volume).toBeEnabled();
  expect((await script).headers()["content-type"]).toMatch(/^(text|application)\/javascript\b/);
  expect((await stylesheet).headers()["content-type"]).toMatch(/^text\/css\b/);
  expect(await page.evaluate(async () => (await document.fonts.load("700 18px Fraunces")).length)).toBeGreaterThan(0);
  await expect.poll(() => volume.evaluate(el => getComputedStyle(el).getPropertyValue("--percent"))).toMatch(/%$/);
});

test("the player cannot be framed even by its own origin", async ({ request, context, page, baseURL }) => {
  await authorizePlayer(request, context, baseURL!);
  await page.route("**/csp-parent", route => route.fulfill({
    contentType: "text/html",
    body: '<iframe src="/"></iframe>',
  }));
  const frameResponse = page.waitForResponse(`${baseURL}/`);
  const blocked = page.waitForEvent("console", message => message.text().includes("frame-ancestors 'none'"));
  await page.goto("/csp-parent");
  expect((await frameResponse).status()).toBe(200);
  await blocked;
});

test("the invitation redeems under its hashed CSP and the HTTPS player can open WSS", async ({
  request, page, baseURL,
}) => {
  const token = await createInvitation(request);
  const secureSocket = "wss://127.0.0.1:8000/api/v1/playback/ws";
  let socketAttempted = false;
  await page.routeWebSocket(secureSocket, async (socket) => {
    socketAttempted = true;
    await socket.close();
  });
  await page.route(`${publicOrigin}/**`, async (route) => {
    const response = await route.fetch({
      url: route.request().url().replace(publicOrigin, baseURL!),
      headers: { ...await route.request().allHeaders(), "X-Forwarded-Proto": "https" },
    });
    await route.fulfill({ response });
  });
  const redemption = page.waitForResponse(response =>
    response.url() === `${publicOrigin}/invitation` && response.request().method() === "POST",
  );
  const cspErrors: string[] = [];
  page.on("console", message => {
    if (message.text().includes("connect-src")) cspErrors.push(message.text());
  });
  await page.goto(`${publicOrigin}/invitation#token=${encodeURIComponent(token)}`);
  expect((await redemption).status()).toBe(204);
  await page.waitForURL(`${publicOrigin}/`);
  await expect.poll(() => socketAttempted ? true : cspErrors[0] ?? false).toBe(true);
});

test("the panel can be framed at the Home Assistant origin but not elsewhere", async ({ page }) => {
  const prefix = `${ADMIN_URL}/api/hassio_ingress/test`;
  const panel = `${prefix}/admin/`;
  await page.route(`${prefix}/**`, async (route) => {
    // Model Supervisor stripping the ingress prefix and supplying verified identity.
    const response = await route.fetch({
      url: `${ADMIN_URL}${route.request().url().slice(prefix.length)}`,
      headers: {
        ...await route.request().allHeaders(),
        "X-HA-Verified-User": "admin",
        "X-HA-Verified-Source": "supervisor",
        "X-HA-Verified-Groups": "system-admin",
      },
    });
    await route.fulfill({ response });
  });
  await page.route("**/csp-parent", route => route.fulfill({
    contentType: "text/html",
    body: `<iframe src="${panel}"></iframe>`,
  }));

  await page.goto(`${ADMIN_URL}/csp-parent`);
  await expect(page.frameLocator("iframe").getByRole("heading", { name: "GuestPlayer Admin" })).toBeVisible();
  const blocked = page.waitForEvent("console", message => message.text().includes("frame-ancestors 'self'"));
  await page.goto("/csp-parent");
  await blocked;
});
