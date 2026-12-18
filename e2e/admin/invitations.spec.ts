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

  await page.getByLabel("Start date").fill(localInput(new Date(Date.now() - 60 * 60 * 1000)));
  await page.getByLabel("End date").fill(localInput(new Date(Date.now() + 2 * 60 * 60 * 1000)));
  await page.getByLabel("Usage limit").fill("2");
  const generate = page.getByRole("button", { name: "Generate invitation" });
  await expect(generate).toBeDisabled();
  await page.getByLabel("Volume").check();
  await generate.click();

  const token = await page.locator(".token-text").textContent();
  expect(token).toBeTruthy();
  const qr = page.getByAltText("Invitation link QR code");
  await expect(qr).toBeVisible();
  await expect.poll(() => qr.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);
  await expect(page.locator("table").last()).not.toContainText(token ?? "");
});

test("admin can deactivate a device and access is denied afterward", async ({ page, context }) => {
  await page.goto(`${ADMIN_URL}/admin/`);
  const deviceRow = page.getByRole("row", { name: /E2E Active Device/ });
  await expect(deviceRow).toContainText("Active");
  page.once("dialog", (dialog) => void dialog.accept());
  await deviceRow.getByRole("button", { name: "Deactivate" }).click();
  await expect(deviceRow).toContainText("Inactive");

  const response = await context.request.get("/api/v1/session", {
    headers: { Cookie: "gp_access=e2e-active-device-token" },
  });
  expect(response.status()).toBe(401);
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
  const { token } = await created.json();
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
  const rows = page.getByRole('row').filter({ hasText: 'Pixel 8' });
  await expect(rows).toHaveCount(2);
  const keys = await rows.locator('code').allTextContents();
  expect(new Set(keys).size).toBe(2);
  const row = rows.filter({ hasText: keys[0] });
  await expect(row.getByText('Android 15 · Chrome 131.0.6778.81')).toBeVisible();
  await expect(row.getByText(/^\d{2}:\d{2} \d{2}-\d{2}-\d{4}$/)).toBeVisible();
  page.once('dialog', (dialog) => void dialog.accept());
  await row.getByRole('button', { name: 'Deactivate' }).click();
  await expect(row.getByRole('cell', { name: 'Inactive' })).toBeVisible();
  await expect(rows.filter({ hasText: keys[1] }).getByRole('cell', { name: 'Active' })).toBeVisible();
  const statuses = await Promise.all(sessions.map(async (cookie) =>
    (await request.get('/api/v1/session', { headers: { Cookie: cookie } })).status(),
  ));
  expect(statuses.sort()).toEqual([200, 401]);
});

test("admin can deactivate and delete a used invitation and directly delete a full invitation", async ({ page }) => {
  await page.goto(`${ADMIN_URL}/admin/`);
  const invitationSection = page.locator("section").filter({ has: page.getByRole("heading", { name: "Invitations" }) });
  const exhaustedRow = invitationSection.getByRole("row").filter({ hasText: "1 / 1" });
  await expect(exhaustedRow.getByRole("cell", { name: "Full", exact: true })).toBeVisible();

  const activeRow = invitationSection.getByRole("row").filter({
    has: page.getByRole("cell", { name: "seek", exact: true }),
  });
  const deviceRow = page.getByRole("row", { name: /E2E Deletion Device/ });
  await expect(activeRow.locator(".status-active")).toBeVisible();
  await expect(deviceRow).toBeVisible();
  page.once("dialog", (dialog) => void dialog.accept());
  await activeRow.getByRole("button", { name: "Deactivate" }).click();
  await expect(activeRow.getByRole("cell", { name: "Inactive", exact: true })).toBeVisible();
  await expect(deviceRow).toBeVisible();
  page.once("dialog", (dialog) => void dialog.accept());
  await activeRow.getByRole("button", { name: "Delete", exact: true }).click();
  await expect(activeRow).toHaveCount(0);
  await expect(deviceRow).toHaveCount(0);
  const exhaustedDevice = page.getByRole("row", { name: /E2E Exhausted Device/ });
  await expect(exhaustedDevice).toBeVisible();
  page.once("dialog", (dialog) => void dialog.accept());
  await exhaustedRow.getByRole("button", { name: "Delete", exact: true }).click();
  await expect(exhaustedRow).toHaveCount(0);
  await expect(exhaustedDevice).toHaveCount(0);
});

test("admin rejects invalid invitation date and usage boundaries", async ({ page }) => {
  await page.goto(`${ADMIN_URL}/admin/`);
  const start = page.getByLabel("Start date");
  const end = page.getByLabel("End date");
  const limit = page.getByLabel("Usage limit");
  const generate = page.getByRole("button", { name: "Generate invitation" });
  await page.getByLabel("Volume").check();

  await start.fill(localInput(new Date(Date.now() - 60 * 60 * 1000)));
  await end.fill(localInput(new Date(Date.now() - 30 * 60 * 1000)));
  await generate.click();
  await expect(page.getByRole("alert")).toContainText("End date must be after the start date.");

  await start.fill(localInput(new Date(Date.now() + 60 * 60 * 1000)));
  await end.fill(localInput(new Date(Date.now() + 370 * 24 * 60 * 60 * 1000)));
  await generate.click();
  await expect(page.getByRole("alert")).toContainText("one year ahead");

  await end.fill(localInput(new Date(Date.now() + 2 * 60 * 60 * 1000)));
  await limit.evaluate((element) => element.removeAttribute("max"));
  await limit.fill("17");
  await generate.click();
  await expect(page.getByRole("alert")).toContainText("between 1 and 16");
});

test("admin page is protected when ingress headers are absent", async ({ browser }) => {
  const context = await browser.newContext();
  const response = await context.request.get(`${ADMIN_URL}/admin/`, {
    headers: { "X-HA-Verified-Source": "internet" },
  });
  expect(response.status()).toBe(404);
  await context.close();
});
