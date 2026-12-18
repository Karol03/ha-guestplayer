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
