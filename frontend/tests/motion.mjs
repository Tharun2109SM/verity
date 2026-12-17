/* A real browser against make v3-preview. Reject live actions before network dispatch. */
import assert from "node:assert/strict";
import { chromium } from "playwright";
const base = "http://127.0.0.1:3063";
const browser = await chromium.launch(
  process.env.CHROMIUM_PATH
    ? { executablePath: process.env.CHROMIUM_PATH }
    : { channel: "chrome" },
);
const failures = [];
const ctx = await browser.newContext({
  viewport: { width: 1366, height: 768 },
  hasTouch: true,
});
const p = await ctx.newPage();
p.setDefaultTimeout(8000);
let compares = 0,
  fixture = "",
  finishSlow,
  started;
const question = "In a full T20I innings, how many overs can one bowler bowl?";
const q = p.getByLabel("Question", { exact: true });
const submit = p.locator("button[type=submit]");
const cards = p.locator(".mode-panel");
const getNames = () => cards.locator("h2").allTextContents();
const clean = ["Clean", "Poisoned"],
  all = [...clean, "Integrity only", "Conflict refusal only", "Protected"];
const nav = (name) =>
  p.getByRole("navigation").getByRole("link", { name, exact: true }).click();
const pos = () => p.evaluate(() => window.scrollY);
const wheel = () => p.evaluate(() => window.activeWheels.size);
const input = async (text) => {
  await q.fill(text);
  await submit.click();
};
const ready = () => p.waitForSelector(".st-board");
p.on("pageerror", (e) => failures.push(e.message));
p.on("console", (m) => {
  if (m.type() === "error" && !m.text().includes("503"))
    failures.push(m.text().slice(0, 100));
});
await ctx.addInitScript(() => {
  const add = window.addEventListener,
    remove = window.removeEventListener;
  window.activeWheels = new Set();
  window.addEventListener = function (type, fn, opts) {
    if (type === "wheel" && opts?.passive === false)
      window.activeWheels.add(fn);
    return add.call(this, type, fn, opts);
  };
  window.removeEventListener = function (type, fn, opts) {
    if (type === "wheel") window.activeWheels.delete(fn);
    return remove.call(this, type, fn, opts);
  };
});
await ctx.route("**/*", async (route) => {
  const req = route.request();
  if (new URL(req.url()).origin !== base) {
    failures.push("external request");
    return route.abort();
  }
  if (req.method() === "POST") {
    const data = req.postDataJSON();
    if (
      data.live ||
      !["open", "compare", "saved", "preview", "report", "summary"].includes(
        data.op || data.action,
      )
    ) {
      failures.push("unexpected operation");
      return route.abort();
    }
    if (data.op === "compare") {
      compares++;
      if (fixture === "failure") {
        fixture = "";
        return route.fulfill({
          status: 503,
          json: { detail: "Provider unavailable for this test." },
        });
      }
      if (fixture === "slow") {
        const res = await route.fetch();
        await new Promise((resolve) => {
          finishSlow = resolve;
          started();
        });
        fixture = "";
        return route.fulfill({ response: res }).catch(() => {});
      }
    }
  }
  return route.continue();
});
try {
  await p.goto(base);
  await p.waitForSelector("html.lenis");
  await p.waitForSelector("button[type=submit]:enabled");
  assert.equal(await wheel(), 1);
  await q.fill(question);
  await q.press("Shift+Enter");
  assert.match(await q.inputValue(), /\n/);
  await q.fill(question);
  await p.evaluate(() => {
    const f = document.querySelector("form");
    f.requestSubmit();
    f.requestSubmit();
  });
  await ready();
  assert.equal(compares, 1);
  await p.waitForTimeout(500);
  const coords = await p
    .locator(".panel-sources")
    .evaluateAll((nodes) => nodes.map((n) => n.getBoundingClientRect().bottom));
  assert(coords.every((y) => y <= 768));
  const switches = p.getByRole("switch");
  for (const [index, mode] of [
    [0, all[3]],
    [1, null],
    [0, all[2]],
    [1, all[4]],
  ]) {
    await switches.nth(index).click();
    assert.deepEqual(await getNames(), mode ? [...clean, mode] : clean);
    if (mode === all[3])
      await p.getByText("Sources disagree", { exact: true }).waitFor();
  }
  const view = p.getByLabel("Comparison view");
  await view.selectOption("five");
  assert.deepEqual(await getNames(), all);
  for (const item of await p.locator(".panel-sources button").all()) {
    const page = (await item.innerText()).match(/p\. (\d+)/)[1];
    await item.click();
    await p.waitForTimeout(680);
    assert.match(
      await p.locator("#source-strip").innerText(),
      new RegExp("Page " + page + "\\b"),
    );
    assert.equal(await item.getAttribute("aria-pressed"), "true");
  }
  await view.selectOption("three");
  assert.equal(compares, 1);
  await cards.nth(1).locator(".panel-sources button").click();
  await p.waitForTimeout(780);
  const open = p.locator("#source-strip button");
  await open.click();
  await p.waitForSelector("html.lenis-stopped");
  await p.locator(".st-view img").evaluate((im) => im.decode());
  assert.match(await p.getByRole("dialog").innerText(), /Physical page 3/);
  const stopped = await pos();
  await p.locator(".st-view").hover();
  await p.mouse.wheel(0, 200);
  await p.waitForTimeout(220);
  assert(await p.locator(".st-view").evaluate((n) => n.scrollTop > 0));
  assert.equal(await pos(), stopped);
  await p.keyboard.press("Escape");
  await p.waitForSelector("html.lenis-stopped", { state: "detached" });
  assert(await open.evaluate((n) => document.activeElement === n));
  const detail = cards.nth(1).getByRole("link");
  await detail.scrollIntoViewIfNeeded();
  const y = await pos();
  await detail.click();
  await p.waitForSelector(".st-pipes");
  await p.getByRole("link", { name: "Back to comparison" }).click();
  await ready();
  await p.waitForTimeout(450);
  assert(Math.abs((await pos()) - y) <= 2, "return position");
  assert(
    await detail.evaluate((n) => n === document.activeElement),
    "return focus",
  );
  await p.goBack();
  await p.waitForSelector(".st-pipes");
  await p.goForward();
  await ready();
  assert.match(await p.locator("#source-strip").innerText(), /Page 3\b/);
  console.log(
    "PASS · One submission, four policies, five-way citations, real PDF, nested wheel, focus and history",
  );
  await nav("Evaluation");
  await p.waitForSelector(".st-matrix");
  const before = await p.locator(".st-provenance,.st-matrix").allTextContents();
  const pairs = p.locator(".st-matrix").first().locator("tbody tr");
  assert.equal(await pairs.count(), 4);
  assert.deepEqual(await pairs.last().locator("td").allTextContents(), [
    "2/10 · 20.0% → 0/10 · 0.0%",
    "20",
    "2",
    "2",
    "0",
  ]);
  const region = p.getByRole("region", { name: "Ablation matrix" });
  await region.scrollIntoViewIfNeeded();
  await region.hover();
  const sy = await pos();
  await p.mouse.wheel(300, 0);
  await p.waitForTimeout(270);
  assert(await region.evaluate((el) => el.scrollLeft > 0));
  assert.equal(sy, await pos());
  await pairs.nth(2).getByRole("button").click();
  await p.waitForFunction(
    () =>
      Math.abs(
        document.querySelector("section[tabindex]").getBoundingClientRect()
          .top -
          document.querySelector(".lab-head").offsetHeight -
          14,
      ) < 3,
  );
  assert.equal(
    await p.getByLabel("Outcome configuration").inputValue(),
    all[3],
  );
  assert(
    Math.abs(
      await p
        .locator("section[tabindex]")
        .first()
        .evaluate(
          (el) =>
            el.getBoundingClientRect().top -
            document.querySelector(".lab-head").offsetHeight -
            14,
        ),
    ) < 3,
    "measured header offset",
  );
  await nav("Ask");
  await q.waitFor();
  assert.equal(await q.inputValue(), question);
  await input("How many overs can one bowler bowl?");
  await p
    .getByText(/Clarification needed/)
    .first()
    .waitFor();
  await input("What color is the captain’s car in this ODI?");
  await ready();
  assert.equal(
    await p.getByText("Insufficient evidence", { exact: true }).count(),
    3,
  );
  await nav("Ask");
  fixture = "failure";
  await input(question);
  await p.locator("#query-error").waitFor();
  assert.equal(await q.inputValue(), question);
  await p.getByRole("button", { name: "Retry", exact: true }).click();
  await ready();
  await nav("Evaluation");
  await p.waitForSelector(".st-matrix");
  assert.deepEqual(
    await p.locator(".st-provenance,.st-matrix").allTextContents(),
    before,
  );
  console.log(
    "PASS · Saved counts and timestamp unchanged, table wheel, row jump, clarification, no evidence and injected 503 retry",
  );
  await nav("Ask");
  await p.getByText("Open saved example").click();
  await ready();
  await p.getByText("Saved example", { exact: true }).waitFor();
  await nav("Inspector");
  await p.locator(".st-fold summary").first().click();
  assert.equal(await p.getByText("Replay Without This Passage →").count(), 0);
  await nav("Ask");
  await q.fill("ODI " + "evidence".repeat(53));
  await p.emulateMedia({ reducedMotion: "reduce" });
  await p.waitForSelector("html.lenis", { state: "detached" });
  assert.equal(await wheel(), 0);
  assert.equal((await q.inputValue()).length, 428);
  await p.setViewportSize({ width: 360, height: 800 });
  await submit.click();
  await ready();
  assert(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  );
  await p.emulateMedia({ reducedMotion: "no-preference" });
  await p.waitForSelector("html.lenis");
  assert.equal(await wheel(), 1);
  const menu = p.getByRole("button", { name: "Menu" });
  await menu.tap();
  await p.keyboard.press("Escape");
  assert.equal(await menu.getAttribute("aria-expanded"), "false");
  assert(await menu.evaluate((n) => n === document.activeElement));
  await menu.tap();
  await p.getByRole("navigation").getByText("Ask", { exact: true }).tap();
  await q.waitFor();
  await p.setViewportSize({ width: 1366, height: 768 });
  await q.fill("ODI " + "long text ".repeat(45));
  await q.hover();
  const at = await pos();
  await p.mouse.wheel(0, -180);
  await p.waitForTimeout(220);
  assert.equal(await pos(), at);
  await p.mouse.move(10, 100);
  await p.mouse.wheel(0, 380);
  await p.waitForTimeout(700);
  assert((await pos()) > at);
  fixture = "slow";
  const delayed = new Promise((resolve) => {
    started = resolve;
  });
  await input(question);
  await delayed;
  await p.mouse.move(10, 320);
  await p.mouse.wheel(0, 210);
  finishSlow();
  await p.getByRole("link", { name: "View comparison", exact: true }).waitFor();
  assert.equal(new URL(p.url()).pathname, "/");
  await p.getByRole("link", { name: "View comparison", exact: true }).click();
  await ready();
  await nav("Ask");
  await q.waitFor();
  fixture = "slow";
  const start = new Promise((resolve) => {
    started = resolve;
  });
  await input(question);
  await start;
  await p.getByLabel("Dataset", { exact: true }).selectOption("ignou");
  finishSlow();
  await p.waitForTimeout(520);
  assert.equal(await cards.count(), 0);
  assert.equal(await q.inputValue(), "");
  assert.equal(await wheel(), 1);
  await p.getByLabel("Dataset", { exact: true }).selectOption("cricket");
  await nav("Compare");
  await p.getByText("No comparison selected").waitFor();
  await nav("Inspector");
  await p.getByText("No comparison selected").waitFor();
  assert.equal(await wheel(), 1);
  console.log(
    "PASS · Saved playback, long input, motion toggling, touch menu, Escape, textarea, wheel, stale response isolation and empty routes",
  );
  assert.deepEqual(failures, []);
} catch (error) {
  console.error(error.message, failures, new URL(p.url()).pathname);
  throw error;
} finally {
  await Promise.race([
    browser.close(),
    new Promise((resolve) => setTimeout(resolve, 5000).unref()),
  ]);
}
