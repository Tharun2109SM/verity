/* Run against make v3-preview with the saved ICC report. Browser sends only local, unmetered requests. */
import assert from "node:assert/strict";
import { mkdirSync, readFileSync } from "node:fs";
import { chromium } from "playwright";
import AxeBuilder from "@axe-core/playwright";
const dest = "../tmp/locked/final";
mkdirSync(dest, { recursive: true });
const base = "http://127.0.0.1:3063";
const browser = await chromium.launch({
  ...(process.env.CHROMIUM_PATH
    ? { executablePath: process.env.CHROMIUM_PATH }
    : { channel: "chrome" }),
  args: ["--enable-unsafe-swiftshader"],
});
const errors = [],
  violations = [];
try {
  const ctx = await browser.newContext({
    viewport: { width: 1440, height: 930 },
    reducedMotion: "reduce",
  });
  const p = await ctx.newPage();
  p.setDefaultTimeout(14000);
  const btn = (name) => p.getByRole("button", { name, exact: true }).first();
  const nav = (name) =>
    p.getByRole("navigation").getByRole("link", { name, exact: true }).click();
  const check = async (name) => {
    const a = await new AxeBuilder({ page: p })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();
    for (const v of a.violations)
      violations.push([
        name,
        v.id,
        v.nodes.length,
        v.nodes.slice(0, 3).map((n) => n.target),
        v.nodes[0].failureSummary,
      ]);
    console.log("axe", name, a.violations.length);
  };
  const capture = async (name) => {
    await p.mouse.move(0, 0);
    await p.evaluate(() => document.fonts.ready);
    for (const [width, height] of [
      [1440, 930],
      [1366, 768],
      [1280, 850],
      [1024, 768],
      [768, 1024],
      [390, 844],
      [360, 800],
      [720, 465],
    ]) {
      await p.setViewportSize({ width, height });
      await p.evaluate(() => window.scrollTo(0, 0));
      await p.waitForTimeout(260);
      const overflow = await p.evaluate(
        () => document.documentElement.scrollWidth - innerWidth,
      );
      assert.equal(overflow, 0, name + " overflow at " + width);
      await p.screenshot({ path: dest + "/" + name + width + ".png" });
    }
    await p.setViewportSize({ width: 1440, height: 930 });
    await p.waitForTimeout(300);
    await check(name);
  };
  p.on("console", (m) => {
    if (["error", "warning"].includes(m.type()))
      errors.push(m.type() + " " + m.text().slice(0, 155));
  });
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("response", (r) => {
    if (r.status() >= 400)
      errors.push(r.status() + " " + new URL(r.url()).pathname);
  });
  p.on("requestfailed", (r) => {
    if (!r.failure()?.errorText.includes("ABORTED"))
      errors.push(r.failure()?.errorText + " " + new URL(r.url()).pathname);
  });
  await ctx.route("**/*", (r) => {
    const req = r.request();
    if (new URL(req.url()).origin !== base) {
      errors.push("External request");
      return r.abort();
    }
    if (req.method() === "POST") {
      const x = req.postDataJSON();
      if (
        x.live ||
        ![
          "saved",
          "summary",
          "studio",
          "open",
          "compare",
          "preview",
          "page",
          "report",
          "omit",
          "replay",
        ].includes(x.op || x.action)
      ) {
        errors.push("Unexpected operation");
        return r.abort();
      }
    }
    return r.continue();
  });
  await p.goto(base);
  const dataset = p.getByLabel("Dataset", { exact: true });
  const submit = () => btn("Compare answers").click();
  const pick = async (n) =>
    p.locator(".example-list>div+div button").nth(n).click();
  await btn("View sources").click();
  await p.locator(".st-register code").waitFor();
  await p.keyboard.press("Escape");
  await capture("ask");
  await submit();
  await p.locator(".st-alert").waitFor();
  await dataset.selectOption("ignou");
  await p.getByLabel("Session", { exact: true }).selectOption("2025-07");
  await pick(1);
  await submit();
  await p.locator(".mode-panel").first().waitFor();
  await p.locator("#source-strip button").click();
  const image = async () => {
    await p.locator(".st-view img").waitFor();
    assert(
      await p.locator(".st-view img").evaluate(async (im) => {
        await im.decode();
        return im.naturalWidth > 24;
      }),
    );
    await btn("Zoom in").click();
    await btn("Zoom out").click();
  };
  await image();
  await check("viewer");
  await p.keyboard.press("Escape");
  assert.equal(await p.locator(".st-board article").count(), 3);
  await dataset.selectOption("cricket");
  await p.getByLabel("Format", { exact: true }).selectOption("T20I");
  await pick(0);
  await submit();
  await p.locator("[data-mode=Protected] a").click();
  await btn("number").click();
  assert.deepEqual(await p.locator(".st-sheet ins").allTextContents(), ["7"]);
  await nav("Ask");
  await p
    .getByLabel("Question", { exact: true })
    .fill("In a full T20I innings, how many overs can one bowler bowl?");
  await submit();
  await p.locator(".measure").first().waitFor();
  assert.deepEqual(
    await p.locator(".measure span:first-child").allTextContents(),
    ["4", "5", "4"],
  );
  await capture("compare");
  await p.locator("[data-mode=Protected] a").click();
  await p.locator(".st-pipes").waitFor();
  await capture("inspector");
  await btn("number").click();
  await btn("sentence").click();
  await btn("word").click();
  await btn("Open original PDF").click();
  await image();
  await p.keyboard.press("Escape");
  for (const x of await p.locator(".st-pipes button").all()) await x.click();
  await p
    .locator(".st-fold summary")
    .filter({ hasText: "E1 ·" })
    .first()
    .click();
  await btn("Replay Without This Passage →").click();
  await p.locator("[data-replay]").waitFor();
  console.log("Replay", await p.locator("[data-replay] h3").innerText());
  await nav("Evaluation");
  await p.locator(".st-matrix").first().waitFor();
  await capture("evaluation");
  await btn("Chart correct answers and abstentions").click();
  await p.locator(".st-plot svg").first().waitFor();
  await btn("Hide chart").click();
  const questions = p.locator(".st-ledger button[aria-expanded]");
  assert.equal(await questions.count(), 30);
  await p.getByLabel("Sort ledger").selectOption("Question A–Z");
  await p.getByLabel("Search ledger").fill("Powerplay");
  assert((await questions.count()) > 0 && (await questions.count()) < 30);
  await p.getByLabel("Search ledger").fill("");
  await p.getByLabel("Filter outcomes").selectOption("REFUSED");
  assert.equal(await questions.count(), 3);
  await questions.first().click();
  assert.equal(await p.locator(".st-predictions article").count(), 5);
  for (const f of ["CSV", "JSON"]) {
    const [file] = await Promise.all([
      p.waitForEvent("download"),
      btn(f).click(),
    ]);
    const body = readFileSync(await file.path(), "utf8");
    assert(body.includes("Saved ICC benchmark") && body.includes("REFUSED"));
    if (f === "JSON") {
      const rows = JSON.parse(body).rows;
      assert.equal(rows.length, 3);
      assert(
        rows.every(
          (x) =>
            !x.groundTruth &&
            !x.group &&
            !x.predictions.some((p) => p.expected),
        ),
      );
    }
  }
  await p.getByLabel("Filter outcomes").selectOption("PASS");
  await questions.first().click();
  for (const width of [1440, 768, 390, 320]) {
    await p.setViewportSize({ width, height: 844 });
    const overflows = await p
      .locator(".st-ledger, .st-predictions, .st-ledger td, .st-ledger button")
      .evaluateAll((els) =>
        els
          .filter((el) => el.scrollWidth > el.clientWidth + 1)
          .map((el) => el.tagName + "." + el.className),
      );
    assert.deepEqual(
      overflows,
      [],
      "Ledger overflow at " + width + " " + overflows.slice(0, 4).join(", "),
    );
    if (width === 390) {
      await p.locator(".st-predictions").scrollIntoViewIfNeeded();
      await p.screenshot({ path: dest + "/ledger390.png" });
    }
  }
  await p.setViewportSize({ width: 1440, height: 930 });
  await p.locator(".st-predictions .st-citation").first().click();
  await image();
  await p.keyboard.press("Escape");
  await nav("Inspector");
  await p.locator(".st-pipes").waitFor();
  await p.reload();
  await p.getByText("Trace unavailable in this tab").waitFor();
  await p.goto(base);
  assert.equal(await p.locator("canvas").count(), 0);
  await dataset.selectOption("ignou");
  await pick(0);
  await submit();
  await p.locator(".st-board article a").last().click();
  await p
    .locator(".st-fold summary")
    .filter({ hasText: "E1 ·" })
    .first()
    .click();
  await btn("Replay Without This Passage →").click();
  await p.locator("[data-replay]").waitFor();
  console.log("IGNOU replay", await p.locator("[data-replay] h3").innerText());
  await nav("Ask");
  await p.getByLabel("Session", { exact: true }).selectOption("2026-01");
  await pick(2);
  await submit();
  await p.locator(".st-board").waitFor();
  await p.goto(base + "/lab?mode=custom");
  await p.locator(".target").first().waitFor();
  await capture("custom");
  await ctx.close();
  const access = JSON.parse(
    readFileSync("../.local-store/access.json", "utf8"),
  );
  const owner = await browser.newContext({
    httpCredentials: {
      username: "owner",
      password: access.OWNER_ACCESS,
      origin: base,
    },
    reducedMotion: "reduce",
  });
  await owner.route("**/*", (route) => {
    const req = route.request();
    if (new URL(req.url()).origin !== base) return route.abort();
    if (req.method() === "POST") {
      const b = req.postDataJSON();
      if (
        b.live ||
        !["open", "summary", "report", "studio"].includes(b.op ?? b.action)
      ) {
        errors.push("Unexpected private operation");
        return route.abort();
      }
    }
    return route.continue();
  });
  const priv = await owner.newPage();
  priv.setDefaultTimeout(13000);
  priv.on("pageerror", (e) => errors.push(e.message));
  priv.on("console", (m) => {
    if (m.text().includes("Content Security Policy"))
      errors.push("Blocked page image");
  });
  await priv.goto(base + "/?dataset=ignou");
  await priv.getByLabel("Session", { exact: true }).waitFor();
  await priv
    .getByLabel("Question", { exact: true })
    .fill("What is the maximum duration of the BAM programme?");
  await priv.locator(".st-query button[type=submit]").click();
  await priv.locator("#source-strip button").click();
  await priv.locator(".st-view img").waitFor();
  assert(
    await priv.locator(".st-view img").evaluate(async (im) => {
      await im.decode();
      return im.naturalWidth > 500;
    }),
  );
  await priv.keyboard.press("Escape");
  await priv.getByRole("link", { name: "Evaluation", exact: true }).click();
  await priv.getByRole("button", { name: /Owner sign-in/ }).click();
  await priv.getByLabel("Filter group").selectOption("target");
  assert.equal(
    await priv.locator(".st-ledger button[aria-expanded]").count(),
    10,
  );
  await priv.locator(".st-ledger button[aria-expanded]").first().click();
  assert(
    !(await priv.locator(".st-predictions p").first().innerText()).includes(
      "owner access required",
    ),
  );
  await priv.getByLabel("Filter group").selectOption("control");
  assert.equal(
    await priv.locator(".st-ledger button[aria-expanded]").count(),
    20,
  );
  await priv.getByRole("button", { name: /Return to public/ }).click();
  await priv.locator(".st-matrix").nth(1).waitFor();
  assert.equal(await priv.getByLabel("Filter group").count(), 0);
  await owner.close();
  assert.deepEqual(errors, []);
  assert.equal(violations.length, 0);
  console.log("Studio browser checks passed");
} finally {
  console.log({ errors }, JSON.stringify(violations));
  await Promise.race([
    browser.close(),
    new Promise((resolve) => {
      setTimeout(resolve, 5000).unref();
    }),
  ]);
}
