import { defineConfig, devices } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const apiPort = 8011;
const frontendPort = 5174;
const runId = `${process.pid}-${Date.now()}`;
const tempDirectory = join(tmpdir(), `expiry-scanner-e2e-${runId}`);
const databasePath = join(tempDirectory, "expiry.db");
mkdirSync(tempDirectory, { recursive: true });

process.env.E2E_API_PORT = String(apiPort);
process.env.E2E_TEMP_DIRECTORY = tempDirectory;

const databaseUrl = `sqlite:///${databasePath.replace(/\\/g, "/")}`;

export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  globalTeardown: "./e2e/global-teardown.ts",
  use: {
    baseURL: `http://127.0.0.1:${frontendPort}`,
    trace: "on-first-retry",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: [
    {
      command:
        process.platform === "win32"
          ? "powershell -NoProfile -ExecutionPolicy Bypass -File .\\e2e\\start-backend.ps1"
          : `cd ../backend && python -c "from app.core.migrations import ensure_migration_baseline; ensure_migration_baseline()" && python -m alembic upgrade head && python -m uvicorn app.main:app --host 127.0.0.1 --port ${apiPort}`,
      url: `http://127.0.0.1:${apiPort}/api/v1/health`,
      reuseExistingServer: false,
      env: {
        DATABASE_URL: databaseUrl,
        JWT_SECRET: `e2e-${runId}`,
        CORS_ORIGIN: `http://127.0.0.1:${frontendPort}`,
        E2E_API_PORT: String(apiPort),
        PRODUCT_IMAGE_DIRECTORY: join(tempDirectory, "product-images"),
        OLLAMA_BASE_URL: "http://127.0.0.1:11434",
        OLLAMA_MODEL: "qwen3:1.7b",
      },
    },
    {
      command: `npm run dev -- --host 127.0.0.1 --port ${frontendPort} --strictPort --bypass-lock`,
      url: `http://127.0.0.1:${frontendPort}`,
      reuseExistingServer: false,
      env: {
        VITE_API_URL: `http://127.0.0.1:${apiPort}/api/v1`,
      },
    },
  ],
});

