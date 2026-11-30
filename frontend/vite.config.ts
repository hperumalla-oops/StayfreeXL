import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Built to ../web/dist, which FastAPI serves at "/". `npm run dev` proxies the API to the backend on :3000.
const api = ["/auth", "/me", "/voice-profile", "/consultations", "/status", "/healthz", "/readyz", "/metrics",
  "/phrases", "/drugs", "/demo", "/files", "/public", "/static", "/admin", "/internal"];

export default defineConfig({
  plugins: [react()],
  build: { outDir: "../web/dist", emptyOutDir: true, assetsDir: "assets" },
  server: { port: 5173, proxy: Object.fromEntries(api.map((p) => [p, "http://localhost:3000"])) },
});
