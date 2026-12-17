import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";
export async function testPublic(guest, base) {
  mkdirSync("../tmp/final", { recursive: true });
  const page = await guest.newPage(),
    errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const shot = async (name) => {
    await page.evaluate(() => document.fonts.ready);
    assert.equal(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      true,
      name + " overflow",
    );
    await page.screenshot({
      path: "../tmp/final/" + name + ".png",
      fullPage: true,
      animations: "disabled",
    });
  };
  for (const [name, width, height] of [
    ["desktop", 1440, 980],
    ["tablet", 834, 1080],
    ["mobile", 390, 844],
  ]) {
    await page.setViewportSize({ width, height });
    await page.goto(base + "/research/legacy-home");
    await page.waitForTimeout(750);
    await page.getByRole("button", { name: "Poisoned", exact: true }).click();
    await page.getByRole("button", { name: "Protected", exact: true }).click();
    await page.evaluate(() =>
      document.getElementById("method").scrollIntoView({ behavior: "instant" }),
    );
    await page.waitForTimeout(580);
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
    await shot("home-" + name);
    await page.getByRole("link", { name: "Explore the lab" }).click();
    await page.getByRole("button", { name: "BAM duration" }).waitFor();
    await page.getByRole("button", { name: "Compare", exact: true }).click();
    await page.locator(".reading").waitFor();
    assert.equal(await page.locator(".panel .answer").count(), 3);
    assert.match(await page.locator(".clean .answer").innerText(), /6 years/);
    await shot("lab-" + name);
    await page.getByText("Inspect ranking").last().click();
    await page.locator("dialog").waitFor();
    await page.keyboard.press("Escape");
    await page.getByText("Ambiguous query", { exact: true }).click();
    await page.getByRole("button", { name: "Compare", exact: true }).click();
    await page.getByText("Clarification needed").waitFor();
    assert.equal(await page.locator(".panel").count(), 0);
    await page.getByText("Use the January", { exact: false }).click();
    await page.locator(".reading").waitFor();
    await page.getByText("Security lab", { exact: true }).click();
    await page.getByText("Run tamper test").click();
    await page
      .getByText("Approved snapshot verified", { exact: true })
      .waitFor();
    await shot("security-" + name);
    await page.getByText("Document vault", { exact: true }).first().click();
    await page
      .getByText("Snapshot verified", { exact: true })
      .first()
      .waitFor();
    await page.getByText("Evaluation", { exact: true }).first().click();
    await page.getByText("Scores pending independent review").waitFor();
  }
  assert.deepEqual(errors, []);
  await page.close();
  console.log(
    "Legacy private Chrome desktop, tablet and mobile passed including real tamper checks",
  );
}
