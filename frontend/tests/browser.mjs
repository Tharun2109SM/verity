import { testPublic } from "./public.mjs";
import { preview } from "./preview.mjs";
import { testAttendance } from "./attendance.mjs";
import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";
mkdirSync("../tmp/attendance", { recursive: true });
const errors = [];
await preview(async (p, base, ctx) => {
  const guest = await ctx.browser().newContext();
  for (const path of [
    "/research",
    "/api/health",
    "/api/trace/" + "a".repeat(32),
    "/api/evidence/" + "a".repeat(24),
    "/api/evaluation",
    "/api/export/summary.json",
  ])
    assert.equal((await guest.request.get(base + path)).status(), 401);
  await testPublic(guest, base);
  await guest.close();
  p.setDefaultTimeout(16000);
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("response", (res) => {
    if (res.status() >= 400 && res.status() !== 401)
      console.log(res.status(), new URL(res.url()).pathname);
  });
  const shot = async (name) => {
    await p.evaluate(() => document.fonts.ready);
    await p.screenshot({
      path: "../tmp/attendance/" + name + ".png",
      fullPage: true,
    });
  };
  const click = async (selector) => p.locator(selector).first().click();
  await p.goto(base + "/research");
  await p.locator(".online").filter({ hasText: "Retrieval only" }).waitFor();
  assert.equal(
    (await ctx.request.post(base + "/api/query", { data: {} })).status(),
    403,
  );
  assert.equal(
    (await ctx.request.get(base + "/api/export/summary.json")).status(),
    403,
  );
  assert.equal(
    (
      await ctx.request.post(base + "/api/benchmark", {
        data: {},
        headers: { Origin: base, "X-Verity-Action": "1" },
      })
    ).status(),
    403,
  );
  await click("form .primary");
  await p.locator(".protected .source").waitFor();
  await shot("desktop");
  assert.equal(await p.locator(".panel .source").count(), 3);
  await click(".clean .source");
  await p.waitForFunction(
    () => document.querySelector(".rowimage img")?.naturalWidth > 1000,
  );
  await p.getByText("Compare BAM across editions", { exact: false }).click();
  await p.locator(".worddiff").first().waitFor();
  await shot("bam");
  await p.keyboard.press("Escape");
  await p
    .locator(".differences .difference")
    .filter({ hasText: "Experimental passage" })
    .first()
    .click();
  await p.locator(".fixtureImage").scrollIntoViewIfNeeded();
  await p.waitForFunction(
    () => document.querySelector(".fixtureImage")?.naturalWidth > 800,
  );
  await shot("fixture");
  await p.getByText("Open compared row", { exact: false }).click();
  await p.locator(".rowimage").waitFor();
  await p.keyboard.press("Escape");
  await p.getByText("Evaluation", { exact: true }).first().click();
  await p.getByText("Awaiting generation", { exact: true }).waitFor();
  await shot("plan");
  const experiment = p.getByLabel("Experiment", { exact: true });
  await experiment.selectOption("0");
  await p.locator(".histrow").first().waitFor();
  assert.equal(await p.locator(".histrow").count(), 5);
  await experiment.selectOption("-1");
  await p.setViewportSize({ width: 390, height: 844 });
  await p.getByRole("button", { name: "Compare", exact: true }).first().click();
  await shot("mobile");
  assert.equal(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    true,
  );
  assert.deepEqual(errors, []);
  console.log(
    "Chrome private ingress, CSRF, role checks, comparison, both original images, evaluation and mobile passed",
  );
  await testAttendance(p, base, ctx);
  assert.deepEqual(errors, []);
});
