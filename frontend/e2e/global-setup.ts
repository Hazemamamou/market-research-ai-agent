import { spawn, type ChildProcess } from "node:child_process";
import { writeFileSync } from "node:fs";

const processFile = ".next/e2e-servers.json";

async function waitForServer(
  url: string,
  process: ChildProcess,
  timeoutMs: number,
) {
  const deadline = Date.now() + timeoutMs;

  while (Date.now() < deadline) {
    if (process.exitCode !== null) {
      throw new Error(`Test server exited before ${url} became ready`);
    }

    try {
      const response = await fetch(url);

      if (response.ok) return;
    } catch {
      // The server is still starting.
    }

    await new Promise((resolve) => setTimeout(resolve, 250));
  }

  throw new Error(`Timed out waiting for ${url}`);
}

export default async function globalSetup() {
  const backend = spawn(process.execPath, ["e2e/mock-backend.mjs"], {
    stdio: "inherit",
  });
  const frontend = spawn(
    process.execPath,
    [".next/standalone/server.js"],
    {
      env: {
        ...process.env,
        FASTAPI_URL: "http://127.0.0.1:18000",
        HOSTNAME: "127.0.0.1",
        PORT: "3000",
      },
      stdio: "inherit",
    },
  );

  writeFileSync(
    processFile,
    JSON.stringify({ backend: backend.pid, frontend: frontend.pid }),
  );

  try {
    await Promise.all([
      waitForServer("http://127.0.0.1:18000/health", backend, 30_000),
      waitForServer("http://127.0.0.1:3000", frontend, 30_000),
    ]);
  } catch (error) {
    backend.kill();
    frontend.kill();
    throw error;
  }
}
