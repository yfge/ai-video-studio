import { defineConfig } from "@playwright/test";

const baseURL = "http://127.0.0.1:3197";
export default defineConfig({
  testDir: ".",
  testMatch: "studio.spec.ts",
  workers: 1,
  use: { baseURL, trace: "retain-on-failure", screenshot: "only-on-failure" },
  webServer: {
    command: "npm run start -- --hostname 127.0.0.1 --port 3197",
    cwd: process.cwd(),
    url: baseURL,
    reuseExistingServer: false,
  },
});
