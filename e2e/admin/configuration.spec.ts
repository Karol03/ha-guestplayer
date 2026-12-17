import { test, expect } from "@playwright/test";
import { ADMIN_URL } from "../urls";

test("admin route does not expose a player page", async ({ page }) => {
  const response = await page.goto(`${ADMIN_URL}/`);
  expect(response?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: /GuestPlayer/ })).toHaveCount(0);
});
