import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

declare const process: { env: Record<string, string | undefined> };

// Built to ../web/dist, which FastAPI serves at "/". `npm run dev` proxies the API to the backend on :3000.
const api = ["/auth", "/me", "/voice-profile", "/consultations", "/status", "/healthz", "/readyz", "/metrics",
  "/phrases", "/drugs", "/demo", "/files", "/public", "/static", "/admin", "/internal"];

// On Vercel the CDN serves index.html directly (FastAPI never sees it), so fill in the app name at build time.
const appName = {
  name: "app-name",
  transformIndexHtml: (html: string) =>
    process.env.VERCEL ? html.replaceAll("{{APP_NAME}}", process.env.APP_NAME || "Stayfree XL") : html,
};

export default defineConfig({
  plugins: [react(), appName],
  build: { outDir: "../web/dist", emptyOutDir: true, assetsDir: "assets" },
  server: { port: 5173, proxy: Object.fromEntries(api.map((p) => [p, "http://localhost:3000"])) },
});
