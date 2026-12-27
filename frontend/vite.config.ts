import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const api = process.env.API_URL ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": api, "/media": api } },
  preview: { proxy: { "/api": api, "/media": api } },
  test: { environment: "jsdom" },
});
