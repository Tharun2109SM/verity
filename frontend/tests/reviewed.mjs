import { chromium } from "playwright";
import { readFileSync, mkdirSync } from "node:fs";
import assert from "node:assert/strict";
mkdirSync("tmp/activation", { recursive: true, mode: 0o700 });
const base = "http://127.0.0.1:3000",
  read = (p) => JSON.parse(readFileSync(p));
const { RESEARCH_ACCESS } = read(".local-store/access.json"),
  run = read("backend/plan.json").id;
const summary = read("results/" + run + "/summary.json"),
  ledger = () => read(".local-store/activation-v2/ledger.json").entries.length,
  count = ledger();
const b = await chromium.launch({ channel: "chrome" });
try {
  const guest = await b.newPage();
  await guest.route("**/*", (r) =>
    new URL(r.request().url()).origin === base ? r.continue() : r.abort(),
  );
  await guest.goto(base);
  assert.equal(
    (await guest.request.get(base + "/api/evaluation")).status(),
    401,
  );
  await guest.goto(base + "/lab");
  await guest.getByText("Evaluation", { exact: true }).first().click();
  await guest
    .getByText("Reviewed results available in Research")
    .waitFor({ timeout: 6000 });
  await guest.close();
  const p = await b.newPage({
    httpCredentials: { username: "research", password: RESEARCH_ACCESS },
    viewport: { width: 1440, height: 950 },
  });
  const errors = [],
    blocked = [];
  p.on("pageerror", (e) => errors.push(e.message));
  await p.route("**/*", (r) => {
    const url = new URL(r.request().url());
    if (
      url.origin !== base ||
      /\/(compare|query|replay|benchmark)$/.test(url.pathname)
    ) {
      blocked.push(url.pathname);
      return r.abort();
    }
    return r.continue();
  });
  p.setDefaultTimeout(8000);
  const received = p.waitForResponse(
    (r) => r.url().endsWith("/api/evaluation") && r.status() === 200,
  );
  await p.goto(base + "/research");
  const report = await (await received).json();
  assert.equal(report.judgments.length, 150);
  assert.equal(report.run.completed, 150);
  assert.equal(report.summary.model, summary.model);
  assert.deepEqual(report.summary.modes, summary.modes);
  assert(
    !JSON.stringify(report).match(
      /"(expected|related_rows|source_row|rationale|calls_raw|usage|request|group|answer_key)":/,
    ),
  );
  await p.locator(".online").filter({ hasText: "OpenAI enabled" }).waitFor();
  await p.getByText("Evaluation", { exact: true }).first().click();
  await p.getByText("Answer quality", { exact: true }).waitFor();
  await p.getByText("Recorded evidence replay", { exact: false }).waitFor();
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(400);
  await p.screenshot({ path: "tmp/activation/dashboard.png" });
  for (const metric of [
    "Target errors",
    "Controls preserved",
    "Recovery",
    "Accuracy",
  ]) {
    await p.getByRole("button", { name: metric, exact: true }).first().click();
    assert.equal(await p.locator("button.histrow").count(), 5);
  }
  for (let n = 0; n < 5; n++) {
    await p.locator("button.histrow").nth(n).click();
    assert.equal(await p.locator(".judgment").count(), 30);
  }
  await p.locator(".judgment").first().click();
  await p.getByLabel("Close inspector").first().waitFor();
  await p.keyboard.press("Escape");
  await p.setViewportSize({ width: 390, height: 844 });
  await p.evaluate(() => window.scrollTo(0, 0));
  await p.waitForTimeout(400);
  await p.screenshot({ path: "tmp/activation/dashboard-mobile.png" });
  assert(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  );
  await p.getByRole("button", { name: "Compare", exact: true }).first().click();
  await p.getByText("Load saved example", { exact: true }).click();
  await p.waitForFunction(
    () => document.querySelectorAll(".panel .sourceMode").length === 3,
  );
  for (const s of await p.locator(".panel .sourceMode").allTextContents())
    assert(s.includes("Saved example"));
  assert.deepEqual(errors, []);
  assert.deepEqual(blocked, []);
  assert.equal(count, ledger());
  console.log(
    "Chrome verified homepage, guest lab, 401, authenticated metrics, 150 judgments, replay, evidence, mobile, stored example, no new spend.",
  );
} finally {
  await b.close();
}
