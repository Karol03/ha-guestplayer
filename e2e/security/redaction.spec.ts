import { test, expect } from "@playwright/test";
import { ADMIN_URL } from "../urls";

test("public admin endpoint is denied without ingress identity", async ({ request }) => {
  const response = await request.get(`${ADMIN_URL}/api/v1/admin/config`);
  expect(response.status()).toBe(401);
});

test("admin assets are denied outside supervisor ingress", async ({ request }) => {
  const missing = await request.get(`${ADMIN_URL}/admin`);
  expect(missing.status()).toBe(404);
  const invalid = await request.get(`${ADMIN_URL}/admin`, {
    headers: {
      "X-HA-Verified-Source": "internet",
      "X-HA-Verified-User": "admin",
    },
  });
  expect(invalid.status()).toBe(404);
});

test("new device and invitation routes require administrator ingress identity", async ({ request }) => {
  expect((await request.get(`${ADMIN_URL}/api/v1/admin/devices`)).status()).toBe(401);
  expect((await request.get(`${ADMIN_URL}/api/v1/admin/invitations`)).status()).toBe(401);
});

test("player API does not accept legacy header identities", async ({ request }) => {
  const response = await request.get("/api/v1/session", {
    headers: { "X-HA-User": "user", "X-Device-Key": "e2e-active-device-key" },
  });
  expect(response.status()).toBe(401);
  expect(await response.text()).not.toContain("e2e-active-device");
});

test("legacy links redeem in the browser without exposing tokens in admin lists", async ({ page, request }) => {
  const origin = "https://127.0.0.1:8000";
  const legacy = await request.get("/invitation?token=e2e-active-token", {
    headers: { "X-Forwarded-Proto": "https" },
    maxRedirects: 0,
  });
  expect(legacy.status()).toBe(303);
  expect(legacy.headers()["set-cookie"]).toBeUndefined();
  const location = legacy.headers()["location"];
  expect(location).toBe("/invitation#token=e2e-active-token");

  await page.route(`${origin}/**`, async (route) => {
    // Stand in for a TLS-terminating proxy without altering the browser's Origin header.
    const response = await route.fetch({
      url: route.request().url().replace(origin, "http://127.0.0.1:8000"),
      headers: {
        ...await route.request().allHeaders(),
        "user-agent": "Redaction Tablet",
        "X-Forwarded-Proto": "https",
      },
      maxRedirects: 0,
    });
    await route.fulfill({ response });
  });
  const redemption = page.waitForResponse((response) =>
    response.url() === `${origin}/invitation` && response.request().method() === "POST",
  );
  await page.goto(`${origin}${location}`);
  const redeemed = await redemption;
  expect(redeemed.status()).toBe(204);
  await page.waitForURL(`${origin}/`);
  const accessToken = (await page.context().cookies(origin)).find(({ name }) => name === "gp_access")?.value;
  expect(accessToken).toBeTruthy();

  const admin = { "X-HA-Verified-User": "admin", "X-HA-Verified-Source": "supervisor" };
  const devices = await request.get(`${ADMIN_URL}/api/v1/admin/devices`, { headers: admin });
  const invitations = await request.get(`${ADMIN_URL}/api/v1/admin/invitations`, { headers: admin });
  const devicesBody = await devices.text();
  expect(devicesBody).toContain("Redaction Tablet");
  for (const body of [devicesBody, await invitations.text()]) {
    expect(body).not.toContain(accessToken);
    expect(body).not.toContain("e2e-active-token");
    expect(body).not.toContain("token_hash");
  }
  await page.unrouteAll({ behavior: "wait" });
});

test("the guest server has no admin routes or admin frontend", async ({ request }) => {
  const admin = { "X-HA-Verified-User": "admin", "X-HA-Verified-Source": "supervisor" };
  for (const path of ["/admin/", "/api/v1/admin/config", "/api/v1/admin/devices", "/api/v1/admin/invitations"]) {
    expect((await request.get(path, { headers: admin })).status()).toBe(404);
  }
});
