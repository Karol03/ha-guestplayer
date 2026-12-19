import { expect, test } from "@playwright/test";
import { ADMIN_URL } from "../urls";

test.use({
  extraHTTPHeaders: {
    "X-HA-Verified-User": "admin",
    "X-HA-Verified-Source": "supervisor",
    "X-HA-Verified-Groups": "system-admin",
  },
});

for (const { width, colorScheme } of [{ width: 320, colorScheme: "dark" }, { width: 1280, colorScheme: "light" }] as const) {
  test(`admin opens and dismisses grouped details by keyboard at ${width}px in ${colorScheme} mode`, async ({ page }) => {
    await page.setViewportSize({ width, height: 640 });
    await page.emulateMedia({ colorScheme });
    await page.goto(`${ADMIN_URL}/admin/`);
    const invitation = page.getByRole("article", { name: "Invitation e2e-active" });
    const device = invitation.getByRole("button", { name: /^E2E Player Volume Device / });
    await expect(device).toBeVisible();
    const mark = device.locator("svg.user-mark");
    await expect(mark).toHaveAttribute("viewBox", "-2 -2 64 44");
    await expect(mark.locator("path")).toHaveAttribute("color", "#753D92");
    expect(await device.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(true);
    await device.focus();
    await page.keyboard.press("Enter");
    const dialog = page.getByRole("dialog", { name: "Device details" });
    await expect(dialog.getByText("E2E Player Volume Device", { exact: true })).toBeVisible();
    await expect(dialog.getByText(/^\d{2}:\d{2} \d{2}-\d{2}-\d{4}$/)).toBeVisible();
    await expect(dialog.getByRole("button", { name: "Close dialog" })).toBeFocused();
    expect(await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(true);
    await page.keyboard.press("Escape");
    await expect(dialog).not.toBeVisible();
    await expect(device).toBeFocused();
    const shield = invitation.getByRole("button", { name: "Permissions: e2e-active" });
    await shield.focus();
    await page.keyboard.press("Enter");
    const permissions = page.getByRole("dialog", { name: "Permissions" });
    await expect(permissions.getByRole("listitem")).toHaveText("Volume");
    await expect(permissions.getByRole("button")).toHaveCount(1);
    await page.keyboard.press("Escape");
    await expect(shield).toBeFocused();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
  });
}

test("Escape parks pending creation and the same dialog keeps the eventual sharing result", async ({ page }) => {
  let release = () => {};
  const hold = new Promise<void>((resolve) => { release = resolve; });
  let requests = 0;
  await page.route("**/api/v1/admin/invitations", async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    requests++;
    await hold;
    await route.continue();
  });
  await page.goto(`${ADMIN_URL}/admin/`);
  const opener = page.getByRole("button", { name: "New invitation" });
  const dialog = page.getByRole("dialog", { name: "New invitation" });
  try {
    await opener.focus();
    await page.keyboard.press("Enter");
    await dialog.getByRole("checkbox", { name: "Volume", exact: true }).check();
    await dialog.getByRole("spinbutton", { name: "Usage limit" }).fill("5");
    await dialog.getByRole("button", { name: "Generate invitation" }).press("Enter");
    await expect.poll(() => requests).toBe(1);
    await page.keyboard.press("Escape");
    await expect(dialog).not.toBeVisible();
    await expect(opener).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(dialog.getByRole("button", { name: /Generating/ })).toBeDisabled();
    await page.keyboard.press("Escape");
  } finally {
    release();
  }
  await expect(page.getByText(/Invitation created.*sharing details/)).toBeVisible();
  await expect(dialog).not.toBeVisible();
  await opener.press("Enter");
  const token = await dialog.getByRole("textbox", { name: "Invitation token" }).inputValue();
  expect(token).not.toBe("");
  expect(requests).toBe(1);
  await page.keyboard.press("Escape");
  await expect(page.getByText(token)).toHaveCount(0);
});

test("Escape dismisses a pending access dialog and reports rejection in the overview", async ({ page }) => {
  let release = () => {};
  const hold = new Promise<void>((resolve) => { release = resolve; });
  let requests = 0;
  await page.route("**/api/v1/admin/devices/*/deactivate", async (route) => {
    requests++;
    await hold;
    await route.fulfill({ status: 409, json: { error: { message: "Device deactivation rejected" } } });
  });
  await page.goto(`${ADMIN_URL}/admin/`);
  const opener = page.getByRole("button", { name: /^E2E Player Volume Device / });
  try {
    await opener.press("Enter");
    const deactivate = page.getByRole("dialog").getByRole("button", { name: "Deactivate device" });
    await deactivate.press("Enter");
    await deactivate.press("Enter");
    await expect.poll(() => requests).toBe(1);
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).not.toBeVisible();
    await expect(opener).toBeFocused();
  } finally {
    release();
  }
  await expect(page.getByRole("alert")).toHaveText("Device deactivation rejected");
  await expect(opener).toBeVisible();
  expect(requests).toBe(1);
});
