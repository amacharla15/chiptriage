import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "e2e-demo",
  use: { baseURL: "http://localhost:4173" },
  webServer: { command: "npx vite preview --mode demo --port 4173", url: "http://localhost:4173" },
});
