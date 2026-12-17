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
  await expect(page.getByAltText("Invitation link QR code")).toBeVisible();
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

test("admin can review invitation states and remove active and full invitations", async ({ page }) => {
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
