import { chromium } from "playwright";
import { readFileSync, mkdirSync } from "node:fs";
import assert from "node:assert/strict";
mkdirSync("tmp/v22/screens", { recursive: true, mode: 0o700 });
const base = "http://127.0.0.1:3000",
  read = (p) => JSON.parse(readFileSync(p));
const { RESEARCH_ACCESS } = read(".local-store/access.json"),
  run = read(".local-store/reviews/v22-plan").data.id;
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
  await p.screenshot({ path: "tmp/v22/screens/dashboard.png" });
  assert.equal(
    report.revision.replay.classification,
    "Conflict resolved after omission",
  );
  assert.equal(report.revision.liveN, 34);
  await p.locator(".pairView").waitFor();
  await p
    .locator(".revision")
    .last()
    .screenshot({ path: "tmp/v22/screens/pair.png" });
  await p.getByText("Inspect original passages", { exact: true }).click();
  await p.getByLabel("Close inspector").first().waitFor();
  await p.keyboard.press("Escape");
  await p.setViewportSize({ width: 820, height: 1080 });
  assert(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  );
  await p.setViewportSize({ width: 1440, height: 950 });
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
  await p.screenshot({ path: "tmp/v22/screens/dashboard-mobile.png" });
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
  await p.locator(".clean .source").first().click();
  await p.waitForFunction(
    () => document.querySelector(".rowimage img")?.naturalWidth > 1000,
  );
  await p.keyboard.press("Escape");
  await p
    .locator(".differences .difference")
    .filter({ hasText: "Experimental passage" })
    .first()
    .click();
  await p.waitForFunction(
    () => document.querySelector(".fixtureImage")?.naturalWidth > 800,
  );
  await p.keyboard.press("Escape");
  // Exercise independent network failure without sending any model request.
  const sent = [];
  await p.route("**/api/query", async (r) => {
    const req = r.request().postDataJSON();
    sent.push(req);
    if (req.mode === "poisoned")
      return r.fulfill({
        status: 503,
        json: { detail: "Test service unavailable" },
      });
    const row = report.judgments.find(
      (j) => j.mode === req.mode && j.question === req.question,
    );
    if (!row)
      return r.fulfill({
        json: {
          missing: ["programme"],
          message: "Select a programme",
          options: [],
          status: "clarify",
          kind: "policy",
        },
      });
    const res = await p.request.get(base + "/api/trace/" + row.trace_id);
    return r.fulfill({ response: res });
  });
  const next = report.judgments.find(
    (j) =>
      j.mode === "protected" &&
      /annual programme fee for MAPC/i.test(j.question),
  );
  const ask = async (q) => {
    await p.getByLabel("Question", { exact: true }).fill(q);
    await p.locator(".querybar .primary").click();
  };
  await ask(next.question);
  await p.locator(".clean .source").first().waitFor();
  await p.locator(".protected .source").first().waitFor();
  await p.locator(".poisoned").getByText("Test service unavailable").waitFor();
  assert.equal(sent.length, 3);
  await ask("What was the fee in the previous session?");
  await p.getByText("Select a programme", { exact: true }).first().waitFor();
  assert.equal(sent.at(-1).edition, "2025-07");
  assert(sent.at(-1).question.includes("MAPC"));
  await ask("What is the minimum duration?");
  await p.waitForTimeout(320);
  assert(!sent.at(-1).programme && !sent.at(-1).question.includes("MAPC"));
  assert.deepEqual(errors, []);
  assert.deepEqual(blocked, []);
  assert.equal(count, ledger());
  console.log(
    "Chrome verified homepage, guest lab, 401, authenticated metrics, 150 judgments, replay, evidence, mobile, stored example, no new spend.",
  );
} finally {
  await b.close();
}
