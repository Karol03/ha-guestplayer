import { test, expect } from "@playwright/test";

test("admin health smoke route is defined", async ({ request }) => {
  const response = await request.get("/api/v1/health");
  expect(response.ok()).toBeTruthy();
});
