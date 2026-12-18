import { test, expect } from "@playwright/test";
import { ADMIN_URL } from "../urls";

const localInput = (date: Date) => {
  const offset = date.getTimezoneOffset() * 60000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
};

test.use({
  extraHTTPHeaders: {
    "X-HA-Verified-User": "admin",
    "X-HA-Verified-Source": "supervisor",
    "X-HA-Verified-Groups": "system-admin",
  },
});

test("admin can generate an invitation and review it without token leakage", async ({ page }) => {
  await page.goto(`${ADMIN_URL}/admin/`);
  await expect(page.getByRole("heading", { name: "GuestPlayer Admin" })).toBeVisible();
  await page.getByRole("button", { name: "New invitation" }).click();

  await page.getByLabel("Start date").fill(localInput(new Date(Date.now() - 60 * 60 * 1000)));
  await page.getByLabel("End date").fill(localInput(new Date(Date.now() + 2 * 60 * 60 * 1000)));
  await page.getByLabel("Usage limit").fill("2");
  const generate = page.getByRole("button", { name: "Generate invitation" });
  await expect(generate).toBeDisabled();
  await page.getByRole("checkbox", { name: "Volume", exact: true }).check();
  await generate.click();

  const token = await page.getByLabel("Invitation token").inputValue();
  const link = await page.getByRole("textbox", { name: "Invitation link" }).inputValue();
  expect(token).toBeTruthy();
  expect(new URL(link).hash).toBe(`#token=${encodeURIComponent(token)}`);
  const qr = page.getByAltText("Invitation link QR code");
  await expect(qr).toBeVisible();
  await expect.poll(() => qr.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);
  await page.getByRole("button", { name: "Close dialog" }).click();
  const card = page.getByRole("article").filter({ hasText: "0 / 2" });
  await expect(card).toHaveCount(1);
  await card.getByRole("button", { name: /Permissions:/ }).click();
  const permissions = page.getByRole("dialog", { name: "Permissions" });
  await expect(permissions.getByRole("listitem")).toHaveText("Volume");
  await expect(permissions).not.toContainText(token);
});

test("admin can deactivate a device and access is denied afterward", async ({ page, context }) => {
  await page.goto(`${ADMIN_URL}/admin/`);
  const session = () => context.request.get("/api/v1/session", {
    headers: { Cookie: `gp_access=${"A".repeat(86)}` },
  });
  expect((await session()).status()).toBe(200);
  const tile = page.getByRole("button", { name: /^E2E Active Device / });
  const inactive = page.getByRole("button", { name: /^E2E Inactive Device / });
  await expect(inactive).toBeVisible();
  await expect(inactive).toBeDisabled();
  await tile.click();
  const deactivate = page.getByRole("dialog").getByRole("button", { name: "Deactivate device" });
  await deactivate.click();
  await deactivate.click();
  await expect(page.getByText("Device deactivated.")).toBeVisible();
  await expect(tile).toBeVisible();
  await expect(tile).toBeDisabled();
  await expect(page.getByRole("heading", { name: "GuestPlayer Admin" })).toBeFocused();
  await tile.focus();
  await expect(tile).not.toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await tile.click({ force: true });
  await expect(page.getByRole("dialog")).toHaveCount(0);

  expect((await session()).status()).toBe(401);
});

test('devices with the same reported model remain separately manageable', async ({ page, request }) => {
  const origin = 'https://127.0.0.1:8000';
  const created = await request.post(`${ADMIN_URL}/api/v1/admin/invitations`, {
    headers: {
      'X-HA-Verified-User': 'admin',
      'X-HA-Verified-Source': 'supervisor',
      'X-HA-Verified-Groups': 'system-admin',
      'X-GuestPlayer-CSRF': '1',
    },
    data: {
      start_at: new Date(Date.now() - 60000).toISOString(),
      end_at: new Date(Date.now() + 600000).toISOString(),
      usage_limit: 2,
      privileges: ['volume'],
    },
  });
  expect(created.ok()).toBeTruthy();
  const { token, invitation } = await created.json();
  const sessions = [];
  for (let i = 0; i < 2; i++) {
    const redeemed = await request.post('/invitation', {
      headers: {
        Cookie: '',
        Origin: origin,
        'X-Forwarded-Proto': 'https',
        'Sec-CH-UA-Model': '"Pixel 8"',
        'Sec-CH-UA-Platform': '"Android"',
        'Sec-CH-UA-Platform-Version': '"15.0.0"',
        'Sec-CH-UA-Full-Version-List': '"Google Chrome";v="131.0.6778.81"',
      },
      data: { token },
    });
    expect(redeemed.status()).toBe(204);
    sessions.push(redeemed.headers()['set-cookie'].split(';')[0]);
  }
  await page.goto(`${ADMIN_URL}/admin/`);
  const card = page.getByRole("article", { name: `Invitation ${invitation.id}` });
  const tiles = card.getByRole("button", { name: /^Pixel 8 · Android 15 · Chrome \d{2}:\d{2}/ });
  await expect(tiles).toHaveCount(2);
  const details = page.getByRole("dialog", { name: "Device details" });
  for (let i = 0; i < 2; i++) {
    const tile = tiles.nth(i);
    const summary = "Pixel 8 · Android 15 · Chrome";
    const joined = /^\d{2}:\d{2} \d{2}-\d{2}-\d{4}$/;
    await expect(tile.getByText(summary, { exact: true })).toBeVisible();
    const joinTime = await tile.getByText(joined).innerText();
    await tiles.nth(i).click();
    await expect(details.getByText(summary, { exact: true })).toBeVisible();
    await expect(details.getByText(joinTime, { exact: true })).toBeVisible();
    await expect(details.locator(".device-summary svg path")).toHaveAttribute("d", (await tile.locator("svg path").getAttribute("d"))!);
    await expect(details.locator("code")).toHaveCount(0);
    await expect(details).not.toContainText("131.0.6778.81");
    await details.getByRole("button", { name: "Close dialog" }).click();
  }
  await tiles.first().click();
  const deactivate = page.getByRole("dialog").getByRole("button", { name: "Deactivate device" });
  await deactivate.click();
  await deactivate.click();
  await expect(page.getByText("Device deactivated.")).toBeVisible();
  await expect(tiles).toHaveCount(2);
  await expect(tiles.first()).toBeDisabled();
  await tiles.nth(1).click();
  await expect(deactivate).toBeEnabled();
  await expect(card.getByText("2 / 2")).toBeVisible();
  const statuses = await Promise.all(sessions.map(async (cookie) =>
    (await request.get('/api/v1/session', { headers: { Cookie: cookie } })).status(),
  ));
  expect(statuses.sort()).toEqual([200, 401]);
});

test("admin can deactivate and delete a used invitation and directly delete a full invitation", async ({ page, request }) => {
  await page.goto(`${ADMIN_URL}/admin/`);
  const active = page.getByRole("article", { name: "Invitation e2e-delete" });
  const exhausted = page.getByRole("article", { name: "Invitation e2e-exhausted" });
  const dialog = page.getByRole("dialog");
  const deactivate = dialog.getByRole("button", { name: "Deactivate invitation" });
  const remove = dialog.getByRole("button", { name: "Delete invitation" });
  await expect(exhausted.getByText("Full", { exact: true })).toBeVisible();
  const deactivateOpener = active.getByRole("button", { name: "Deactivate invitation: e2e-delete" });
  await deactivateOpener.click();
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(deactivateOpener).toBeFocused();
  await deactivateOpener.click();
  await deactivate.click();
  await expect(active.getByText("Inactive", { exact: true })).toBeVisible();
  await expect(active.getByRole("button", { name: /E2E Deletion Device/ })).toBeVisible();
  const session = () => request.get("/api/v1/session", { headers: { Cookie: `gp_access=${"B".repeat(85)}Q` } });
  expect((await session()).status()).toBe(200);
  await active.getByRole("button", { name: "Delete invitation: e2e-delete" }).click();
  await expect(dialog).not.toContainText("e2e-delete");
  await expect(dialog).toContainText("Permanently delete this invitation");
  await remove.click();
  await expect(active).toHaveCount(0);
  await expect(page.getByRole("button", { name: /E2E Deletion Device/ })).toHaveCount(0);
  expect((await session()).status()).toBe(401);
  await expect(exhausted.getByRole("button", { name: /E2E Exhausted Device/ })).toBeVisible();
  await exhausted.getByRole("button", { name: "Delete invitation: e2e-exhausted" }).click();
  await remove.click();
  await expect(exhausted).toHaveCount(0);
});

for (const width of [320, 1280]) {
  test(`invitation shows three rows of two devices without internal scrolling at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 640 });
    const now = new Date();
    const invitations = [6, 7].map((count) => ({
      id: `layout-${count}`, status: "active", usage_count: count, usage_limit: 8, privileges: ["volume"],
      start_at: new Date(now.getTime() - 3_600_000).toISOString(),
      end_at: new Date(now.getTime() + 3_600_000).toISOString(), created_at: now.toISOString(),
    }));
    await page.route("**/api/v1/admin/invitations", (route) => route.fulfill({ json: { items: invitations } }));
    await page.route("**/api/v1/admin/devices", (route) => route.fulfill({
      json: {
        items: invitations.flatMap((invitation) => Array.from({ length: invitation.usage_count }, (_, i) => ({
          id: `${invitation.id}-${i}`, invitation_id: invitation.id, active: true, created_at: now.toISOString(),
          name: `Device ${i + 1} ${i === 0 ? "with a long reported model and operating system name" : "Guest phone"}`,
        }))),
      },
    }));
    await page.goto(`${ADMIN_URL}/admin/`);
    const card = page.getByRole("article", { name: "Invitation layout-6" });
    const grid = card.locator(".device-grid");
    const tiles = grid.getByRole("button");
    await expect(tiles).toHaveCount(6);
    const positions = await tiles.evaluateAll((elements) => elements.map((element) => {
      const { x, y } = element.getBoundingClientRect();
      return { x, y };
    }));
    const [left, right] = positions;
    expect(right.x).toBeGreaterThan(left.x);
    expect(positions.map(({ x }) => x)).toEqual([left.x, right.x, left.x, right.x, left.x, right.x]);
    for (let i = 0; i < positions.length; i += 2) {
      expect(positions[i].y).toBe(positions[i + 1].y);
      if (i > 0) expect(positions[i].y).toBeGreaterThan(positions[i - 2].y);
    }
    expect(await grid.evaluate((el) => el.scrollHeight - el.clientHeight)).toBe(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    const seventh = page.getByRole("article", { name: "Invitation layout-7" }).getByRole("button", { name: /^Device 7 / });
    await seventh.click();
    await expect(page.getByRole("dialog", { name: "Device details" })).toContainText("Device 7");
  });
}

test("admin rejects invalid invitation date and usage boundaries", async ({ page }) => {
  await page.goto(`${ADMIN_URL}/admin/`);
  await page.getByRole("button", { name: "New invitation" }).click();
  const start = page.getByLabel("Start date");
  const end = page.getByLabel("End date");
  const limit = page.getByLabel("Usage limit");
  const generate = page.getByRole("button", { name: "Generate invitation" });
  await page.getByRole("checkbox", { name: "Volume", exact: true }).check();

  await start.fill(localInput(new Date(Date.now() - 60 * 60 * 1000)));
  await end.fill(localInput(new Date(Date.now() - 30 * 60 * 1000)));
  await generate.click();
  await expect(page.getByRole("alert")).toContainText("End date must be after the start date.");

  await start.fill(localInput(new Date(Date.now() + 60 * 60 * 1000)));
  await end.fill(localInput(new Date(Date.now() + 370 * 24 * 60 * 60 * 1000)));
  await generate.click();
  await expect(page.getByRole("alert")).toContainText("one year ahead");

  await end.fill(localInput(new Date(Date.now() + 2 * 60 * 60 * 1000)));
  await limit.fill("17");
  await generate.click();
  await expect(page.getByRole("alert")).toContainText("between 1 and 16");
});

test("admin page is protected without authorized ingress and is absent on the guest server", async ({ browser, request }) => {
  const context = await browser.newContext();
  const response = await context.request.get(`${ADMIN_URL}/admin/`, {
    headers: { "X-HA-Verified-Source": "internet" },
  });
  expect(response.status()).toBe(404);
  const nonAdmin = await context.request.get(`${ADMIN_URL}/admin/`, {
    headers: {
      "X-HA-Verified-User": "guest",
      "X-HA-Verified-Source": "supervisor",
      "X-HA-Verified-Groups": "system-users",
    },
  });
  expect(nonAdmin.status()).toBe(404);
  expect((await request.get("/admin/")).status()).toBe(404);
  await context.close();
});
