/* Read-only browser checks against the local no-generation V3 server. */
import { chromium } from "playwright";
import { readFileSync, mkdirSync } from "node:fs";
import assert from "node:assert/strict";
const base = "http://127.0.0.1:3063";
const browser = await chromium.launch(
  process.env.CHROMIUM_PATH
    ? { executablePath: process.env.CHROMIUM_PATH }
    : { channel: "chrome" },
);
const dest = "../tmp/v3-browser";
mkdirSync(dest, { recursive: true });
const errors = [];
const secrets = Object.values(
  JSON.parse(readFileSync("../.local-store/access.json")),
);
function checkPublic(payload) {
  const json = JSON.stringify(payload);
  assert(
    !secrets.some((secret) => json.includes(secret)),
    "credential in response",
  );
  assert(
    !/"(?:expected|qid|matched|review|group|preliminary|attempts|request|usage|alternatives)"\s*:/.test(
      json,
    ),
    "unexpected private field",
  );
}
try {
  for (const role of ["guest", "research", "owner"]) {
    const key =
      role === "guest"
        ? null
        : JSON.parse(readFileSync("../.local-store/access.json"))[
            role.toUpperCase() + "_ACCESS"
          ];
    const ctx = await browser.newContext({
      httpCredentials: key
        ? { username: role, password: key, origin: base }
        : undefined,
      viewport: { width: 1440, height: 960 },
    });
    await ctx.route("**/*", (route) => {
      const r = route.request();
      if (new URL(r.url()).origin !== base) return route.abort();
      if (r.method() === "POST") {
        const obj = r.postDataJSON();
        if (
          obj.live ||
          !["open", "saved", "offline", "report", "preview"].includes(obj.op)
        ) {
          errors.push("Unexpected action");
          return route.abort();
        }
      }
      return route.continue();
    });
    const p = await ctx.newPage();
    p.on("pageerror", (e) => errors.push(e.message));
    p.setDefaultTimeout(12000);
    const waitOp = (op) =>
      p
        .waitForResponse(
          (r) =>
            r.request().method() === "POST" &&
            r.request().postDataJSON()?.op === op &&
            r.ok(),
        )
        .then((r) => r.json());
    const open = waitOp("open");
    await p.goto(base + (key ? "/research/v3" : "/lab"));
    const meta = await open;
    assert(!meta.live);
    assert.equal(meta.private, !!key);
    const saved = waitOp("saved");
    await p.getByRole("button", { name: "Saved example" }).click();
    checkPublic(await saved);
    await p.getByText("Saved retrieval experiment", { exact: false }).waitFor();
    assert.equal(await p.locator(".answers article").count(), 5);
    const report = waitOp("report");
    await p.getByRole("button", { name: "Evaluation", exact: true }).click();
    const info = await report;
    if (process.env.V3_COMPLETE === "1") assert(info.complete);
    await p.locator(".scoreScroll tbody tr").nth(4).waitFor();
    if (info.complete)
      await p.getByLabel("Compare saved predictions").waitFor();
    assert.equal(await p.locator(".scoreScroll tbody tr").count(), 5);
    if (info.complete) {
      assert.equal(info.count, 150);
      assert.equal(info.details.length, 150);
      assert.equal(new Set(info.details.map((t) => t.run)).size, 150);
      assert.equal(
        info.details.some((t) => t.expected),
        role === "owner",
      );
      assert.equal(info.transitions.length, 6);
      if (role !== "owner") {
        checkPublic(info);
        assert(info.transitions.every((t) => !("matched" in t)));
        assert(
          info.details.every(
            (t) => !("group" in t) && !("qid" in t) && !("review" in t),
          ),
        );
        assert.equal(
          info.details.filter((t) => t.origin === "B gate").length,
          10,
        );
      }
      for (const item of info.details)
        assert(!item.request && !item.preliminary && !item.attempts);
      for (let i = 0; i < 5; i++) {
        const tr = p.locator(".scoreScroll tbody tr").nth(i);
        const name = (await tr.locator("button").innerText()).split(" ↘")[0];
        const heads = (
          await p.locator(".scoreScroll thead th").allTextContents()
        ).slice(1);
        assert.deepEqual(
          await tr.locator("td").allTextContents(),
          heads.map((col) => info.rows[name][col]),
        );
      }
    }
    if (role === "guest") {
      await p.evaluate(() => document.fonts.ready);
      await p.waitForTimeout(350);
      await p.screenshot({ path: dest + "/saved-scores.png", fullPage: true });
    }
    const offline = waitOp("offline");
    await p.locator(".scoreScroll tbody button").nth(3).click();
    assert.equal((await offline).details.length, 30);
    await p.getByText(/Saved retrieval checks/).waitFor();
    if (info.complete) {
      const selector = p.getByLabel("Compare saved predictions");
      assert.equal(await selector.locator("option").count(), 31);
      await selector.selectOption({ index: 6 });
      const panels = p.locator(".savedCompare article");
      await panels.nth(4).waitFor();
      if (role === "guest")
        await p.screenshot({
          path: dest + "/saved-sample.png",
          fullPage: true,
        });
      assert.equal(await panels.count(), 5);
      const sample = info.details.filter((t) => t.mode === "Clean")[5].question;
      for (const [i, t] of info.details
        .filter((t) => t.question === sample)
        .entries()) {
        assert((await panels.nth(i).innerText()).includes(t.answer));
      }
      await panels.nth(3).locator("summary").click();
      assert.equal(await panels.nth(3).locator(".record").count(), 5);
      const image = waitOp("preview");
      await panels.nth(3).locator(".record button").first().click();
      assert((await image).image.startsWith("iVBOR"));
      await p.getByLabel("Close page").click();
      await selector.selectOption({ index: 13 });
      assert.equal(await panels.count(), 5);
      assert(
        (await p.locator(".savedCompare h3").innerText()).includes(
          "eight overs",
        ),
      );
      for (const fmt of ["JSON", "MD", "CSV"]) {
        const [d] = await Promise.all([
          p.waitForEvent("download"),
          p.getByText("Export " + fmt, { exact: true }).click(),
        ]);
        const content = readFileSync(await d.path(), "utf-8");
        if (fmt === "JSON") assert.deepEqual(JSON.parse(content), info);
        else {
          const lines = content
            .trim()
            .split("\n")
            .filter((line) => !line.startsWith("|---"));
          const readLine = (line) =>
            fmt === "MD"
              ? line
                  .slice(1, -1)
                  .split("|")
                  .map((x) => x.trim())
              : line.slice(1, -1).split('","');
          assert.equal(lines.length, 6);
          const cols = readLine(lines[0]).slice(1);
          for (const line of lines.slice(1)) {
            const [name, ...cells] = readLine(line);
            assert.deepEqual(
              cells,
              cols.map((c) => info.rows[name][c]),
            );
          }
        }
        assert(
          content.includes("Protected") && content.includes("Correct controls"),
        );
      }
      if (role === "owner") {
        await p
          .locator(".desk section details")
          .first()
          .locator("summary")
          .click();
        await p.getByText("Expected ·", { exact: false }).first().waitFor();
        await p.locator(".pairScroll tbody button").nth(3).click();
        const changed = p
          .locator("#comparison-3 details")
          .filter({ hasText: "opening Powerplay" });
        await changed.locator("summary").click();
        assert((await changed.innerText()).includes("Expected ·"));
        assert.equal(await changed.locator(".cite").count(), 2);
        // Revisit the public lab with cached Basic credentials in this context.
        const guest = waitOp("open");
        await p.goto(base + "/lab?mode=cricket");
        assert.equal((await guest).private, false);
        await p.getByLabel("Question", { exact: true }).waitFor();
        const publicReport = waitOp("report");
        await p
          .getByRole("button", { name: "Evaluation", exact: true })
          .click();
        checkPublic(await publicReport);
      }
    }
    await p.setViewportSize({ width: 390, height: 844 });
    assert(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    console.log(
      role,
      info.count,
      "predictions",
      info.calls,
      "requests",
      info.complete ? "complete" : "partial",
      "saved comparison and drill-down passed",
    );
    await ctx.close();
  }
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
