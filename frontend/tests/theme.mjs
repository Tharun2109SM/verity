// Run against make v3-preview. Only uses the saved example and local report.
import assert from "node:assert/strict";
import { chromium } from "playwright";
import AxeBuilder from "@axe-core/playwright";

const browser = await chromium.launch(
  process.env.CHROMIUM_PATH
    ? { executablePath: process.env.CHROMIUM_PATH }
    : { channel: "chrome" },
);
try {
  const context = await browser.newContext({
    baseURL: "http://127.0.0.1:3063",
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  page.setDefaultTimeout(12000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const toggle = page.getByRole("button", { name: "Dark mode", exact: true });
  const background = () =>
    page.locator("body").evaluate((el) => getComputedStyle(el).backgroundColor);
  async function checkDark() {
    await page.locator('.theme-key[aria-pressed="true"]').waitFor();
    assert.equal(await background(), "rgb(0, 0, 0)");
    await page.evaluate(() => document.fonts.ready);
    await page.mouse.move(0, 0);
    await page.evaluate(() =>
      Promise.all(
        document
          .getAnimations()
          .filter((a) => a.effect?.getTiming().iterations !== Infinity)
          .map((a) => a.finished.catch(() => {})),
      ),
    );
    const { violations } = await new AxeBuilder({ page })
      .withRules(["color-contrast"])
      .analyze();
    if (violations.length) console.log(violations[0].nodes[0].failureSummary);
    assert.deepEqual(
      violations.flatMap((v) => v.nodes.map((n) => n.target)),
      [],
      page.url(),
    );
    console.log("Dark mode and contrast passed", new URL(page.url()).pathname);
  }
  await page.goto("/");
  await page.locator(".example-list button").first().waitFor();
  const light = await background();
  assert.equal(light, "rgb(246, 245, 240)");
  const question = page.locator("textarea.question-field");
  await question.fill("Test draft");
  await toggle.press("Space");
  assert.equal(await question.inputValue(), "Test draft");
  await checkDark();
  await page.reload();
  await checkDark();
  await page.getByText("Open saved example").click();
  await page.locator(".mode-panel").first().waitFor();
  await checkDark();
  await page
    .getByRole("link", { name: "Inspector", exact: true })
    .first()
    .click();
  await page.getByRole("heading", { name: "Evidence inspector" }).waitFor();
  await checkDark();
  await page.goto("/evaluation");
  await page.locator(".st-ledger tbody tr").first().waitFor();
  await checkDark();
  for (const mode of ["custom", "cricket"]) {
    await page.goto("/lab?mode=" + mode);
    await checkDark();
  }
  await page.goto("/");
  for (const width of [320, 375, 768, 931, 1024, 1440]) {
    await page.setViewportSize({ width, height: 850 });
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      String(width),
    );
    if (width <= 930) {
      await page.getByRole("button", { name: "Menu", exact: true }).click();
      await page
        .getByRole("link", { name: "Evaluation", exact: true })
        .waitFor();
      await page.keyboard.press("Escape");
    }
  }
  await toggle.click();
  await page.reload();
  assert.equal(await background(), light);
  assert.deepEqual(errors, []);
  console.log(
    "Theme persistence, responsive navigation and draft preservation passed",
  );
} finally {
  await browser.close();
}
