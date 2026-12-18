import { test, expect } from "@playwright/test";
import { ADMIN_URL } from "../urls";

test("admin route does not expose a player page", async ({ page }) => {
  const response = await page.goto(`${ADMIN_URL}/`);
  expect(response?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: /GuestPlayer/ })).toHaveCount(0);
});

test("admin persists the guest player switch from the footer", async ({ page }) => {
  await page.setExtraHTTPHeaders({
    "X-HA-Verified-User": "admin",
    "X-HA-Verified-Source": "supervisor",
    "X-HA-Verified-Groups": "system-admin",
  });
  await page.goto(`${ADMIN_URL}/admin/`);
  const footer = page.getByRole("contentinfo");
  const toggle = footer.getByRole("switch", { name: "Guest player" });
  await expect(toggle).toBeChecked();
  await toggle.click();
  await expect(footer.getByRole("status")).toHaveText("Guest player disabled.");
  await page.reload();
  await expect(toggle).not.toBeChecked();
  await expect(footer.getByText("Guest access is disabled")).toBeVisible();
  await toggle.click();
  await expect(footer.getByRole("status")).toHaveText("Guest player enabled.");
});

test("admin configures and persists Auto-cleaning from the footer on a narrow screen", async ({ page, request }) => {
  const headers = {
    "X-HA-Verified-User": "admin",
    "X-HA-Verified-Source": "supervisor",
    "X-HA-Verified-Groups": "system-admin",
  };
  const reset = () => request.put(`${ADMIN_URL}/api/v1/admin/config`, {
    headers: { ...headers, "X-GuestPlayer-CSRF": "1" },
    data: { auto_cleaning: { enabled: false, delay_minutes: null } },
  });
  expect((await reset()).ok()).toBe(true);
  try {
    await page.setExtraHTTPHeaders(headers);
    await page.setViewportSize({ width: 320, height: 750 });
    await page.goto(`${ADMIN_URL}/admin/`);
    const footer = page.getByRole("contentinfo");
    const toggle = footer.getByRole("switch", { name: "Auto-cleaning" });
    const properties = footer.getByRole("button", { name: "Auto-cleaning properties" });
    await expect(toggle).toBeEnabled();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);

    await toggle.press("Enter");
    const dialog = page.getByRole("dialog", { name: "Auto-cleaning" });
    await expect(dialog.getByText("Save both delays before turning on Auto-cleaning.")).toBeVisible();
    const addon = dialog.getByLabel("Add-on invitation delay (minutes)");
    const dashboard = dialog.getByLabel("Dashboard invitation delay (minutes)");
    await addon.fill("525600");
    await dashboard.fill("525599");
    await dialog.getByRole("button", { name: "Save Auto-cleaning settings" }).click();
    await expect(dialog.getByRole("status")).toHaveText("Auto-cleaning settings saved.");
    await dialog.getByRole("button", { name: "Close dialog" }).press("Enter");
    await expect(toggle).toBeFocused();
    await expect(toggle).not.toBeChecked();
    await toggle.press("Space");
    await expect(toggle).toBeChecked();
    await page.reload();
    await expect(toggle).toBeChecked();
    await toggle.press("Space");
    await expect(footer.getByText("Auto-cleaning disabled")).toBeVisible();
    await page.reload();
    await expect(footer.getByText("Auto-cleaning disabled")).toBeVisible();

    await properties.press("Enter");
    await expect(addon).toHaveValue("525600");
    await expect(dashboard).toHaveValue("525599");
  } finally {
    expect((await reset()).ok()).toBe(true);
  }
});
