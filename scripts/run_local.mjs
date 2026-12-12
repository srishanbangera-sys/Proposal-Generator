import { existsSync } from "node:fs";
import { spawn } from "node:child_process";
import path from "node:path";
import process from "node:process";

const ROOT = process.cwd();
const HEALTH_URL = "http://127.0.0.1:8000/api/health";

async function isBackendHealthy() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 800);
  try {
    const res = await fetch(HEALTH_URL, { signal: controller.signal });
    return res.ok;
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

function resolvePythonBin() {
  const unixVenv = path.join(ROOT, ".venv", "bin", "python");
  if (existsSync(unixVenv)) return unixVenv;
  const winVenv = path.join(ROOT, ".venv", "Scripts", "python.exe");
  if (existsSync(winVenv)) return winVenv;
  return "python3";
}

function resolveViteBin() {
  const unixVite = path.join(ROOT, "node_modules", ".bin", "vite");
  if (existsSync(unixVite)) return unixVite;
  const winVite = path.join(ROOT, "node_modules", ".bin", "vite.cmd");
  if (existsSync(winVite)) return winVite;
  return "vite";
}

async function waitForBackend(backendProc) {
  for (let i = 0; i < 60; i += 1) {
    if (backendProc.exitCode !== null) {
      throw new Error(`Backend exited early with code ${backendProc.exitCode}.`);
    }
    if (await isBackendHealthy()) {
      return;
    }
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error("Timed out waiting for FastAPI backend on http://127.0.0.1:8000.");
}

async function main() {
  let backendProc = null;

  if (await isBackendHealthy()) {
    console.log("Backend already running on http://127.0.0.1:8000");
  } else {
    const pythonBin = resolvePythonBin();
    backendProc = spawn(
      pythonBin,
      ["-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000"],
      { cwd: ROOT, stdio: "inherit" }
    );
    await waitForBackend(backendProc);
  }

  const viteProc = spawn(resolveViteBin(), [], {
    cwd: ROOT,
    stdio: "inherit",
    shell: process.platform === "win32",
  });

  const shutdown = (signal = "SIGTERM") => {
    if (viteProc.exitCode === null) viteProc.kill(signal);
    if (backendProc && backendProc.exitCode === null) backendProc.kill(signal);
  };

  process.on("SIGINT", () => {
    shutdown("SIGINT");
  });
  process.on("SIGTERM", () => {
    shutdown("SIGTERM");
  });

  if (backendProc) {
    backendProc.on("exit", (code) => {
      if (viteProc.exitCode === null) viteProc.kill("SIGTERM");
      if (code && code !== 0) process.exit(code);
    });
  }

  viteProc.on("exit", (code) => {
    if (backendProc && backendProc.exitCode === null) backendProc.kill("SIGTERM");
    process.exit(code ?? 0);
  });
}

main().catch((err) => {
  console.error(err?.message || err);
  process.exit(1);
});

