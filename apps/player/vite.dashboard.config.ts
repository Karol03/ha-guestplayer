import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The add-on installs the card in Home Assistant (backend/app/dashboard_card.py); guests never load it.
export default defineConfig({
  plugins: [react()],
  publicDir: false,
  define: { "process.env.NODE_ENV": JSON.stringify("production") },
  build: {
    outDir: "../../dist/dashboard",
    emptyOutDir: true,
    lib: {
      entry: "src/dashboard/PlayerCard.tsx",
      formats: ["es"],
      fileName: () => "guestplayer-player-card.js",
    },
  },
});
