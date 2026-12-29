import { existsSync, readFileSync, rmSync } from "node:fs";
import { join } from "node:path";

export default async function globalTeardown() {
  const tempDirectory = process.env.E2E_TEMP_DIRECTORY;
  if (!tempDirectory) return;

  const pidFile = join(tempDirectory, "backend.pid");
  if (existsSync(pidFile)) {
    const pid = Number(readFileSync(pidFile, "utf8"));
    if (Number.isSafeInteger(pid) && pid > 0) {
      try {
        process.kill(pid, "SIGTERM");
      } catch (error) {
        if (
          !(error instanceof Error) ||
          !("code" in error) ||
          error.code !== "ESRCH"
        ) {
          throw error;
        }
      }
      await new Promise((resolve) => setTimeout(resolve, 500));
    }
  }

  rmSync(tempDirectory, { recursive: true, force: true });
}
