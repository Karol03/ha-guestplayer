import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  base: "./",
  plugins: [react()],
  build: {
    rollupOptions: {
      input: {
        admin: fileURLToPath(new URL("./index.html", import.meta.url)),
        qr: fileURLToPath(new URL("./qr/index.html", import.meta.url)),
        qrPopup: fileURLToPath(new URL("./qr/popup/index.html", import.meta.url)),
      },
    },
  },
});
