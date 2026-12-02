import { readFileSync, rmSync } from "node:fs";

export default function globalTeardown() {
  const processes = JSON.parse(readFileSync(".next/e2e-servers.json", "utf8")) as {
    backend?: number;
    frontend?: number;
  };

  for (const pid of [processes.frontend, processes.backend]) {
    if (!pid) continue;

    try {
      process.kill(pid);
    } catch {
      // The process already exited.
    }
  }

  rmSync(".next/e2e-servers.json", { force: true });
}
