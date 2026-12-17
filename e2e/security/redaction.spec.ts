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

test("redeemed invitation and access tokens never appear in admin lists", async ({ request }) => {
  const redeemed = await request.get("/invitation?token=e2e-active-token", {
    maxRedirects: 0,
    // The local test client stands in for the TLS-terminating proxy.
    headers: { "User-Agent": "Redaction Tablet", "X-Forwarded-Proto": "https" },
  });
  expect(redeemed.status()).toBe(303);
  const accessToken = /gp_access=([^;]+)/.exec(redeemed.headers()["set-cookie"] ?? "")?.[1];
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
});

test("the guest server has no admin routes or admin frontend", async ({ request }) => {
  const admin = { "X-HA-Verified-User": "admin", "X-HA-Verified-Source": "supervisor" };
  for (const path of ["/admin/", "/api/v1/admin/config", "/api/v1/admin/devices", "/api/v1/admin/invitations"]) {
    expect((await request.get(path, { headers: admin })).status()).toBe(404);
  }
});
