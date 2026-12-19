import { test, expect, type Page } from "@playwright/test";
import { renderInvitationQr } from "../../apps/admin/src/services/invitationQr";
import { ADMIN_URL } from "../urls";

const localInput = (date: Date) => {
  const offset = date.getTimezoneOffset() * 60000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
};

async function downloadQr(page: Page) {
  const image = page.getByAltText("Invitation link QR code");
  await expect(image).toBeVisible();
  await expect.poll(() => image.evaluate((element: HTMLImageElement) => element.naturalWidth)).toBeGreaterThan(0);
  const source = await image.getAttribute("src");
  expect(source).toMatch(/^data:image\/png;base64,/);

  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "Download QR code (PNG)" }).click(),
  ]);
  expect(download.suggestedFilename()).toBe("guestplayer-invitation.png");
  const chunks: Buffer[] = [];
  for await (const chunk of await download.createReadStream()) chunks.push(chunk);
  const bytes = Buffer.concat(chunks);
  expect(bytes.subarray(0, 8).toString("hex")).toBe("89504e470d0a1a0a");
  expect(bytes).toEqual(Buffer.from(source!.split(",")[1], "base64"));
  return bytes;
}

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
  await page.getByLabel("Usage limit").fill("32");
  const generate = page.getByRole("button", { name: "Generate invitation" });
  await expect(generate).toBeDisabled();
  await page.getByRole("checkbox", { name: "Volume", exact: true }).check();
  await generate.click();

  const token = await page.getByLabel("Invitation token").inputValue();
  const link = await page.getByRole("textbox", { name: "Invitation link" }).inputValue();
  expect(token).toBeTruthy();
  expect(new URL(link).hash).toBe(`#token=${encodeURIComponent(token)}`);
  const firstPng = await downloadQr(page);
  await page.getByRole("button", { name: "Close dialog" }).click();
  const card = page.getByRole("article").filter({ hasText: "0 / 32" });
  await expect(card).toHaveCount(1);
  await card.getByRole("button", { name: /Permissions:/ }).click();
  const permissions = page.getByRole("dialog", { name: "Permissions" });
  await expect(permissions.getByRole("listitem")).toHaveText("Volume");
  await expect(permissions).not.toContainText(token);

  await permissions.getByRole("button", { name: "Close dialog" }).click();
  await page.getByRole("button", { name: "New invitation" }).click();
  await page.getByRole("checkbox", { name: "Volume", exact: true }).check();
  await generate.click();
  const secondLink = await page.getByRole("textbox", { name: "Invitation link" }).inputValue();
  expect(secondLink).not.toBe(link);
  expect(await downloadQr(page)).not.toEqual(firstPng);
});

test("the built QR pages generate manually or once per Ingress popup", async ({ page }) => {
  let requests = 0;
  let dashboardInvitationId: string | undefined;
  const ingress = "/api/hassio_ingress/test-ingress";
  await page.route(`**${ingress}/**`, async (route) => {
    const url = new URL(route.request().url());
    url.pathname = url.pathname.slice(ingress.length).replace(/^\/+/, "/");
    const createsDashboard = url.pathname === "/api/v1/admin/invitations/fast" && route.request().method() === "POST";
    if (createsDashboard) requests++;
    const response = await route.fetch({ url: url.href });
    if (createsDashboard && response.ok()) dashboardInvitationId = (await response.json()).invitation.id;
    await route.fulfill({ response });
  });
  await page.goto(`${ADMIN_URL}/admin/`);
  const setting = page.getByRole("switch", { name: "Dashboard invitation", exact: true });
  const properties = page.getByRole("button", { name: "Dashboard invitation properties" });
  const dialog = page.getByRole("dialog", { name: "Dashboard invitation" });
  await expect(setting).not.toBeChecked();
  await properties.getByText("Dashboard invitation", { exact: true }).click();
  await expect(dialog).toBeVisible();
  await page.getByRole("button", { name: "Close dialog" }).click();
  await properties.locator("svg").click();
  await expect(dialog).toBeVisible();
  await page.getByRole("button", { name: "Close dialog" }).click();
  await expect(properties).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(dialog).toBeVisible();
  await page.getByLabel("Lifetime (minutes)").fill("15");
  await page.getByLabel("Usage limit").fill("3");
  await page.getByRole("checkbox", { name: "Volume", exact: true }).check();
  await page.getByRole("button", { name: "Save fast invitation settings" }).click();
  await expect(page.getByText("Fast invitation settings saved.")).toBeVisible();
  await page.getByRole("button", { name: "Close dialog" }).click();
  await expect(setting).not.toBeChecked();
  await setting.click();
  await expect(setting).toBeChecked();
  await expect(dialog).toHaveCount(0);
  await page.reload();
  await expect(setting).toBeChecked();

  await page.route(`${ADMIN_URL}/test-dashboard`, (route) =>
    route.fulfill({ contentType: "text/html", body: "<!doctype html><title>Home Assistant dashboard fixture</title>" }),
  );
  await page.goto(`${ADMIN_URL}/test-dashboard`);
  await page.evaluate((src) => {
    const frame = document.createElement("iframe");
    frame.id = "test-qr";
    frame.src = src;
    document.body.append(frame);
  }, `${ingress}/admin/qr/`);
  const frame = page.frameLocator("#test-qr");
  await expect(frame.getByRole("button", { name: "Generate guest invitation" })).toBeVisible();
  expect(requests).toBe(0);
  await page.locator("#test-qr").evaluate((element: HTMLIFrameElement, src) => {
    element.src = src;
  }, `${ingress}/admin/qr/?generate=1`);
  const qr = frame.getByAltText("Guest invitation QR code");
  const link = frame.getByRole("textbox", { name: "Invitation link" });
  await expect.poll(() => qr.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);
  const initialUrl = await link.inputValue();
  expect(new URL(initialUrl).hash).toMatch(/^#token=.+/);
  expect(requests).toBe(1);
  await frame.getByRole("button", { name: "Generate guest invitation" }).click();
  await expect(link).not.toHaveValue(initialUrl);
  await expect(qr).toBeVisible();
  expect(requests).toBe(2);
  await qr.evaluate((element) => { element.ownerDocument.defaultView?.location.reload(); });
  await expect(link).toHaveCount(0);
  expect(requests).toBe(2);

  const popupUrl = `${ingress}//admin/qr/popup/`;
  await page.evaluate((src) => {
    const dialog = document.createElement("dialog");
    const frame = document.createElement("iframe");
    frame.id = "popup-qr";
    frame.sandbox.add("allow-scripts", "allow-same-origin");
    frame.style.width = "400px";
    frame.style.height = "500px";
    frame.src = src;
    const button = document.createElement("button");
    button.textContent = "Share guest invitation";
    button.onclick = () => {
      dialog.append(frame.cloneNode());
      dialog.showModal();
    };
    dialog.onclick = (event) => {
      if (event.target !== dialog) return;
      dialog.replaceChildren();
      dialog.close();
    };
    document.body.append(button, dialog);
  }, popupUrl);
  const openPopup = page.getByRole("button", { name: "Share guest invitation" });
  const popupFrame = page.locator("#popup-qr");
  const popup = page.frameLocator("#popup-qr");
  const popupQr = popup.getByAltText("Guest invitation QR code");
  const popupLink = popup.getByRole("textbox", { name: "Invitation link" });
  const reopen = popup.getByText("Reopen the popup to generate a new invitation.");
  expect(requests).toBe(2);
  await openPopup.click();
  await expect.poll(() => popupQr.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);
  const popupInvitation = await popupLink.inputValue();
  expect(await popupQr.evaluate(async (actual: HTMLImageElement, expectedSrc) => {
    const expected = new Image();
    expected.src = expectedSrc;
    await expected.decode();
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = expected.naturalWidth;
    const ctx = canvas.getContext("2d")!;
    ctx.drawImage(expected, 0, 0);
    const expectedPixels = canvas.toDataURL();
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(actual, 0, 0);
    return canvas.toDataURL() === expectedPixels;
  }, await renderInvitationQr(popupInvitation))).toBe(true);
  const popupMain = popup.locator("main");
  await expect(popupMain).toHaveText("Invitation link");
  expect(await popupMain.evaluate((main) =>
    main.getBoundingClientRect().height < main.ownerDocument.documentElement.clientHeight,
  )).toBe(true);

  for (const [width, height] of [[400, 320], [320, 320], [280, 308]]) {
    await popupFrame.evaluate((frame: HTMLIFrameElement, size) => {
      frame.style.width = `${size.width}px`;
      frame.style.height = `${size.height}px`;
    }, { width, height });
    await expect.poll(() => popupMain.evaluate((main) => {
      const viewport = main.ownerDocument.documentElement;
      return {
        width: viewport.clientWidth,
        height: viewport.clientHeight,
        scrollHeight: viewport.scrollHeight,
      };
    })).toEqual({ width, height, scrollHeight: height });
    await expect(popupQr).toBeInViewport({ ratio: 1 });
    await expect(popupLink).toBeInViewport({ ratio: 1 });
  }
  await popupLink.focus();
  expect(await popupLink.evaluate((input: HTMLInputElement) =>
    input.value.slice(input.selectionStart ?? 0, input.selectionEnd ?? 0),
  )).toBe(popupInvitation);
  expect(requests).toBe(3);

  await popupQr.evaluate((element) => element.ownerDocument.defaultView?.location.reload());
  await expect(reopen).toBeVisible();
  await expect(popupLink).toHaveCount(0);
  expect(requests).toBe(3);
  await Promise.all([
    page.waitForResponse((response) => response.url().endsWith("/admin/qr/popup/") && response.request().isNavigationRequest()),
    popupFrame.evaluate((element: HTMLIFrameElement) => { element.src = element.src; }),
  ]);
  await expect(reopen).toBeVisible();
  await expect(popupQr).toHaveCount(0);
  expect(requests).toBe(3);

  await page.locator("dialog").dispatchEvent("click");
  await openPopup.click();
  await expect(popupLink).toBeVisible();
  expect(await popupLink.inputValue()).not.toBe(popupInvitation);
  expect(requests).toBe(4);
  await page.locator("dialog").dispatchEvent("click");
  await page.goto(`${ADMIN_URL}/admin/`);
  await setting.click();
  await expect(setting).not.toBeChecked();
  await page.goto(`${ADMIN_URL}/test-dashboard`);
  await page.evaluate((src) => {
    const frame = document.createElement("iframe");
    frame.id = "popup-qr";
    frame.src = src;
    document.body.append(frame);
  }, popupUrl);
  await expect(popup.getByRole("alert")).toContainText("Fast invitations are disabled");
  await expect(popupLink).toHaveCount(0);
  await expect(popupQr).toHaveCount(0);

  const headers = { "X-GuestPlayer-CSRF": "1" };
  const path = `${ADMIN_URL}/api/v1/admin/invitations`;
  const manual = await page.request.post(path, { headers, data: {
    start_at: new Date().toISOString(),
    end_at: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
    usage_limit: 1,
    privileges: ["volume"],
  } });
  expect(manual.ok()).toBe(true);
  const { invitation: { id: addonInvitationId } } = await manual.json();
  try {
    expect(dashboardInvitationId).toBeTruthy();
    await page.goto(`${ADMIN_URL}/admin/`);
    const dashboard = page.getByRole("article", { name: `Invitation ${dashboardInvitationId}`, exact: true });
    const addon = page.getByRole("article", { name: `Invitation ${addonInvitationId}`, exact: true });
    for (const colorScheme of ["light", "dark"] as const) {
      await page.emulateMedia({ colorScheme });
      await page.reload();
      await expect(dashboard.getByText("Dashboard invitation", { exact: true })).toBeVisible();
      await expect(addon).toBeVisible();
      await expect(addon.getByText("Dashboard invitation", { exact: true })).toHaveCount(0);
      const regular = await addon.evaluate((card) =>
        getComputedStyle(card).backgroundColor.match(/\d+/g)!.map(Number));
      const lighter = await dashboard.evaluate((card) =>
        getComputedStyle(card).backgroundColor.match(/\d+/g)!.map(Number));
      expect(lighter).toHaveLength(3);
      expect(lighter.every((channel, i) => channel > regular[i])).toBe(true);
    }
    await dashboard.getByRole("button", { name: /Permissions:/ }).click();
    await expect(page.getByRole("dialog", { name: "Permissions" }).getByText("Volume")).toBeVisible();
  } finally {
    expect((await page.request.delete(`${path}/${addonInvitationId}`, { headers })).ok()).toBe(true);
  }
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
  await page.goto(`${ADMIN_URL}/admin/`);
  const card = page.getByRole("article", { name: `Invitation ${invitation.id}` });
  const tiles = card.getByRole("button", { name: /^Pixel 8 · Android 15 · Chrome \d{2}:\d{2}/ });
  await expect(card.getByText("0 / 2")).toBeVisible();
  await expect(tiles).toHaveCount(0);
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
  await expect(card.getByText("2 / 2")).toBeVisible({ timeout: 12_000 });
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
    await expect(details.locator(".device-summary svg path")).toHaveAttribute(
      "d", (await tile.locator("svg:not(.user-mark) path").getAttribute("d"))!,
    );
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

test("admin can deactivate and delete a used invitation and directly delete a full invitation", async ({ page, context, request }) => {
  const observer = await context.newPage();
  await observer.goto(`${ADMIN_URL}/admin/`);
  const observed = observer.getByRole("article", { name: "Invitation e2e-delete" });
  await expect(observed.getByText("Active", { exact: true })).toBeVisible();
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
  await expect(deactivateOpener).toHaveCSS("background-color", "rgb(255, 231, 119)");
  await deactivateOpener.click();
  await expect(deactivate).toHaveCSS("background-color", "rgb(255, 231, 119)");
  await deactivate.click();
  await expect(active.getByText("Inactive", { exact: true })).toBeVisible();
  await expect(active.getByRole("button", { name: /E2E Deletion Device/ })).toBeVisible();
  await observer.bringToFront();
  await expect(observed.getByText("Inactive", { exact: true })).toBeVisible({ timeout: 12_000 });
  await observer.close();
  const session = () => request.get("/api/v1/session", { headers: { Cookie: `gp_access=${"B".repeat(85)}Q` } });
  expect((await session()).status()).toBe(200);
  await active.getByRole("button", { name: "Delete invitation: e2e-delete" }).click();
  await expect(dialog).not.toContainText("e2e-delete");
  await expect(dialog.getByText("Are you sure you want to delete this invitation?", { exact: true })).toBeVisible();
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
  await limit.fill("33");
  await generate.click();
  await expect(page.getByRole("alert")).toContainText("between 1 and 32");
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
  expect((await context.request.get(`${ADMIN_URL}/admin/qr/?generate=1`, {
    headers: { "X-HA-Verified-Source": "internet" },
  })).status()).toBe(404);
  expect((await context.request.get(`${ADMIN_URL}/admin/qr/popup/`, {
    headers: { "X-HA-Verified-User": "" },
  })).status()).toBe(404);
  expect((await context.request.get(`${ADMIN_URL}/admin/qr/popup/`, {
    headers: {
      "X-HA-Verified-User": "guest",
      "X-HA-Verified-Source": "supervisor",
      "X-HA-Verified-Groups": "system-users",
    },
  })).status()).toBe(404);
  expect((await request.get("/admin/")).status()).toBe(404);
  expect((await request.get("/admin/qr/")).status()).toBe(404);
  expect((await request.get("/admin/qr/popup/")).status()).toBe(404);
  await context.close();
});
