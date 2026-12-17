import { spawn } from "node:child_process";
import { randomBytes } from "node:crypto";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve, join } from "node:path";
import { setTimeout as wait } from "node:timers/promises";
import { chromium } from "playwright";

export async function preview(check) {
  const root = resolve(".."),
    webRoot = resolve(process.env.ATTENDANCE_WEB_ROOT || ".");
  const store = mkdtempSync(join(tmpdir(), "verity-qa-"));
  const random = () => randomBytes(32).toString("hex");
  const env = {
    PATH: process.env.PATH,
    HOME: store,
    TMPDIR: tmpdir(),
    INTERNAL_SECRET: random(),
  };
  const base = "http://127.0.0.1:3373";
  const access = random();
  const servers = [];
  let browser;
  try {
    for (const [executable, args, cwd, local] of [
      [
        join(root, ".runtime/bin/python"),
        [
          "-m",
          "uvicorn",
          "backend.api:app",
          "--host",
          "127.0.0.1",
          "--port",
          "8373",
          "--no-access-log",
        ],
        root,
        {
          VERITY_LOCAL: "1",
          VERITY_STORE: store,
          RECORD_SECRET: random(),
          MAX_OPENAI_CALLS: "0",
        },
      ],
      [
        process.execPath,
        [
          "node_modules/next/dist/bin/next",
          "start",
          "-H",
          "127.0.0.1",
          "-p",
          "3373",
        ],
        webRoot,
        {
          RESEARCH_ACCESS: access,
          OWNER_ACCESS: random(),
          BACKEND_URL: "http://127.0.0.1:8373/",
          NEXT_TELEMETRY_DISABLED: "1",
        },
      ],
    ])
      servers.push(
        spawn(executable, args, {
          cwd,
          env: { ...env, ...local },
          stdio: "ignore",
        }),
      );
    for (let n = 0; n < 100; n++) {
      if (servers.some((s) => s.exitCode !== null))
        throw Error("Isolated server could not start");
      if (
        (await fetch(base + "/research").catch(() => null))?.status === 401 &&
        (await fetch("http://127.0.0.1:8373/api/health").catch(() => null))
          ?.status === 401
      )
        break;
      await wait(150);
    }
    browser = await chromium.launch(
      process.env.CHROMIUM_PATH
        ? { executablePath: process.env.CHROMIUM_PATH }
        : { channel: "chrome" },
    );
    const context = await browser.newContext({
      httpCredentials: { username: "research", password: access },
      viewport: { width: 1380, height: 970 },
    });
    await context.route("**/*", (r) =>
      new URL(r.request().url()).origin === base ? r.continue() : r.abort(),
    );
    const page = await context.newPage();
    page.setDefaultTimeout(12000);
    await check(page, base, context);
  } finally {
    await browser?.close();
    for (const s of servers) if (s.exitCode === null) s.kill();
    await Promise.all(
      servers.map((s) =>
        s.exitCode === null ? new Promise((r) => s.once("exit", r)) : null,
      ),
    );
    rmSync(store, { recursive: true, force: true });
  }
}
