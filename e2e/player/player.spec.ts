import { test, expect } from "@playwright/test";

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
    await context.addCookies([{ name: "gp_access", value: "e2e-active-device-token", url: "http://127.0.0.1:8000" }]);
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
