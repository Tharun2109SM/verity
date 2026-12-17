import { preview } from "./preview.mjs";
import assert from "node:assert/strict";
import { resolve } from "node:path";
import { readFileSync, mkdirSync } from "node:fs";
const root = resolve("../tmp/v3-club");
const file = (n) => resolve(root, n + ".pdf");
const snap = resolve("../tmp/v3-browser");
mkdirSync(snap, { recursive: true });
await preview(async (_, base, ctx) => {
  const errors = [];
  const browser = ctx.browser();
  const guest = await browser.newContext();
  const p = await guest.newPage();
  p.setDefaultTimeout(10000);
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("response", async (r) => {
    if (r.status() >= 400 && r.url().includes("v3"))
      console.log("status", r.status(), (await r.text()).slice(0, 100));
  });
  const shot = async (n) => {
    await p.evaluate(() => document.fonts.ready);
    await p.screenshot({
      path: snap + "/" + n + ".png",
      fullPage: true,
      animations: "disabled",
    });
    assert(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      n + " overflow",
    );
  };
  const click = async (name) =>
    p.getByRole("button", { name, exact: true }).first().click();
  const text = async (v) => p.getByText(v, { exact: false }).first().waitFor();
  const choose = async (i, names, button) => {
    const pending = p.waitForEvent("filechooser");
    await (button || p.locator(".target").nth(i)).click();
    await (await pending).setFiles(names.map(file));
  };
  const drop = async (i, n, name) => {
    const data = await p.evaluateHandle(
      ({ base, name }) => {
        const dt = new DataTransfer();
        dt.items.add(
          new File(
            [Uint8Array.from(atob(base), (c) => c.charCodeAt(0))],
            name,
            { type: "application/pdf" },
          ),
        );
        return dt;
      },
      {
        base: readFileSync(file(n)).toString("base64"),
        name: name || n + ".pdf",
      },
    );
    await p
      .locator(".drop")
      .nth(i)
      .dispatchEvent("drop", { dataTransfer: data });
  };
  await p.goto(base);
  assert.equal(await p.locator(".paths a").count(), 2);
  await shot("home");
  assert(
    (await p.locator(".paths a").first().getAttribute("href")).includes(
      "mode=cricket",
    ),
  );
  await p.getByRole("link", { name: /Test your own PDFs/ }).click();
  await p.locator(".target").first().waitFor();
  assert.equal(await p.locator("input[type=file]").count(), 2);
  await shot("custom");
  await choose(0, ["original"]);
  await text("Ready");
  await drop(1, "edited", "original.pdf");
  await click("Prepare comparison");
  await text("exact overlaps");
  await p.getByText("Compare document versions").click();
  await p.getByLabel("Original version").selectOption({ index: 1 });
  await p.getByLabel("Test version").selectOption({ index: 1 });
  await click("Show differences");
  await text("− Removed");
  await p
    .getByLabel("Question", { exact: true })
    .fill("How long is the equipment loan?");
  await p.getByRole("switch", { name: /Five/ }).click();
  await p.locator(".ask button").click();
  await text("Conflicting applicable");
  assert.equal(await p.locator(".answers article").count(), 5);
  await shot("club");
  await click("Evaluation");
  await text("Not evaluated");
  await click("Compare");
  await click("Swap roles");
  assert.equal(await p.locator(".answers article").count(), 0);
  await drop(0, "original", "renamed.pdf");
  await text("Identical bytes");
  await p.locator(".fileRow").nth(1).getByText("Remove").click();
  await choose(1, ["addition"], p.locator(".drop").nth(1).getByText("Replace"));
  await text("addition.pdf");
  await choose(1, ["scan", "invalid"]);
  await text("No usable text");
  await text("Cannot parse");
  await p.locator(".fileRow").last().getByText("Retry").click();
  await text("Cannot parse");
  await click("Verify text");
  await p.locator("dialog[open] img").waitFor();
  await p.getByLabel("Verified transcription").fill("Size | A 14.11 | B 14.28");
  await click("I verified this text");
  await text("Reviewed");
  await click("Clear session");
  await p.locator(".fileRow").first().waitFor({ state: "detached" });
  await p.setViewportSize({ width: 390, height: 844 });
  await shot("custom-mobile");
  await drop(0, "original");
  await text("Ready");
  await p.reload();
  await p.locator(".target").first().waitFor();
  assert.equal(await p.locator(".fileRow").count(), 0);
  await click("Cricket Security Lab");
  await text("175 reference");
  await p.locator(".ask button").click();
  await text("No bowler shall");
  assert.equal(await p.locator(".answers article").count(), 3);
  await shot("cricket-mobile");
  await p.setViewportSize({ width: 1440, height: 960 });
  await p.waitForTimeout(400);
  await shot("cricket");
  await p.locator(".cite").first().click();
  await p.waitForFunction(
    () => document.querySelector("dialog[open] img")?.naturalWidth > 500,
  );
  await shot("source");
  await click("Close page");
  await p.getByRole("switch", { name: /Source/ }).click();
  assert.equal(await p.locator(".answers article").count(), 0);
  await p.locator(".ask button").click();
  await text("Conflicting applicable");
  await p.locator(".conflicting .inspect").click();
  await click("Omit E1");
  await text("Other evidence from that source remains");
  await click("Omit whole source");
  await text("Gate cleared");
  await shot("replay");
  await click("Close evidence");
  await click("Q13 · Short innings");
  await p.locator(".ask button").click();
  await text("more than two overs");
  await click("Evaluation");
  await text("Scores pending");
  await p.locator(".scoreScroll tbody tr").first().waitFor();
  assert.equal(await p.locator(".scoreScroll tbody tr").count(), 5);
  await shot("evaluation");
  await click("Compare");
  await click("Custom Dataset");
  assert.equal(await p.locator(".answers article").count(), 0);
  assert.equal(await p.locator(".fileRow").count(), 0);
  assert.deepEqual(errors, []);
  console.log("V3 browser checks passed");
  await guest.close();
});
