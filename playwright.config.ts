import { delimiter, resolve } from "node:path";
import { defineConfig } from "@playwright/test";

// Two separate backends share one database: the guest app (public port) and the admin app
// (Home Assistant ingress port). Specs reach the admin app through ADMIN_URL in e2e/urls.ts.
const env = {
  GUESTPLAYER_DB: process.env.GUESTPLAYER_E2E_DB ?? ".data/e2e-guestplayer.sqlite3",
  GUESTPLAYER_PUBLIC_URL: "https://127.0.0.1:8000",
};

export default defineConfig({
  testDir: "./e2e",
  use: { baseURL: "http://127.0.0.1:8000" },
  webServer: [
    {
      command: "python e2e/admin/seed_admin.py && python e2e/player/serve_guest.py",
      env: { ...env, PYTHONPATH: [resolve("backend"), resolve("backend/tests")].join(delimiter) },
      url: "http://127.0.0.1:8000/api/v1/health",
      reuseExistingServer: false,
    },
    {
      command: "python -m uvicorn --app-dir backend app.admin_app:app --host 127.0.0.1 --port 8001",
      env,
      url: "http://127.0.0.1:8001/api/v1/admin/config",
      reuseExistingServer: false,
    },
  ],
});
