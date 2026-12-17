import assert from "node:assert/strict";
import { setTimeout as delay } from "node:timers/promises";

export async function testAttendance(p, base, ctx) {
  const typo = "what is the minimum attendace perecentage";
  const correct = "what is the minimum attendance percentage";
  const input = p.getByLabel("Question", { exact: true });
  const edition = p.getByLabel("Prospectus edition");
  const ask = async (text) => {
    await input.fill(text);
    await p.locator(".querybar .primary").click();
  };
  const clarify = async () => {
    await p.locator(".clarification").waitFor();
    assert.equal(await p.locator(".panel,.source,.differences").count(), 0);
    assert.equal(await p.locator(".clarification").count(), 1);
    assert.doesNotMatch(
      await p.locator(".clarification [role=status]").innerText(),
      /\d|%/,
    );
  };
  const check = async (page, phrase) => {
    for (const m of ["clean", "poisoned", "protected"]) {
      const panel = p.locator(".panel." + m);
      await panel.locator(".source").waitFor();
      assert.equal(await panel.locator(".source").count(), 1);
      assert.match(
        await panel.locator(".source").innerText(),
        new RegExp("Page " + page + "\\b", "i"),
      );
      assert.match(await panel.locator(".answer").innerText(), phrase);
      assert.match(
        await panel.locator(".sourceMode").innerText(),
        /Retrieval only/i,
      );
    }
  };
  await edition.selectOption("");
  const events = [];
  p.on("request", (req) => {
    if (req.url().endsWith("/api/compare") || req.url().endsWith("/api/query"))
      events.push(req.postDataJSON()?.question);
  });
  await ask(typo);
  await clarify();
  assert.equal(events.length, 1);
  assert.equal(events[0], typo);
  assert.equal(await input.inputValue(), typo);
  assert.equal(await p.locator(".scopeFields label").count(), 3);
  assert.equal(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    true,
  );
  await p.screenshot({
    path: "../tmp/attendance/clarify-mobile.png",
    fullPage: true,
  });
  await p.setViewportSize({ width: 1400, height: 920 });
  await ask(correct);
  await clarify();
  await p.screenshot({ path: "../tmp/attendance/clarify.png", fullPage: true });
  await edition.selectOption("2026-01");
  await ask(typo);
  await clarify();
  assert.equal(await p.locator(".scopeFields label").count(), 2);
  await p.getByLabel("Programme or course code").fill("Nurse Manager");
  await p.getByRole("combobox", { name: "Class type" }).selectOption("both");
  await p.getByRole("button", { name: "Continue" }).click();
  await check(326, /75 percent.*100 percent/i);
  assert.equal(await input.inputValue(), typo);
  assert.deepEqual(await p.locator(".scopeSummary span").allInnerTexts(), [
    "QPNM",
    "Theory and practicals",
    "January 2026",
  ]);
  await p.screenshot({
    path: "../tmp/attendance/supported.png",
    fullPage: true,
  });
  await p.locator(".protected .source").click();
  await p.getByText(/Section starts on physical page 324/).waitFor();
  await p.waitForFunction(
    () => document.querySelector(".previewpage")?.naturalWidth > 1000,
  );
  await p.keyboard.press("Escape");
  await ask("MSCMACS practical exam eligibility");
  await check(
    108,
    /at least 70% of the practical sessions prescribed for the course/i,
  );
  await p.locator(".clean .source").click();
  await p.getByText(/Section starts on physical page 107/).waitFor();
  assert.match(
    await p.locator(".passage h3").first().innerText(),
    /Computer Science\) \(MSCMACS\)/,
  );
  await p.keyboard.press("Escape");
  await ask("Is practical attendance compulsory in general?");
  await check(20, /Attendance at practical sessions is compulsory/i);
  assert.doesNotMatch(
    await p.locator(".clean .answer").innerText(),
    /%|percent/i,
  );
  await ask("What is the annual fee for MAPC?");
  await p.locator(".clean .source").waitFor();
  assert.match(await p.locator(".clean .source").innerText(), /Page 29/i);
  // Delay a real fee response until the newer ambiguous question has been resolved.
  let release, started;
  const gate = new Promise((r) => (release = r));
  const pending = new Promise((r) => (started = r));
  const slow = async (route) => {
    if (!route.request().postDataJSON().question.includes("fee"))
      return route.continue();
    const res = await route.fetch();
    started();
    await gate;
    await route.fulfill({ response: res }).catch(() => {});
  };
  await p.route("**/api/compare", slow);
  await ask("What is the annual programme fee for MAPC?");
  await pending;
  assert.equal(await p.locator(".panel .source").count(), 0);
  await ask(typo);
  await clarify();
  release();
  await delay(220);
  await clarify();
  await p.unroute("**/api/compare", slow);
  await ask("QPNM hospital practical attendance");
  await check(326, /100 percent/i);
  // A failure response must replace the entire previous comparison.
  await p.route(
    "**/api/compare",
    (route) =>
      route.fulfill({
        status: 503,
        json: { detail: "OpenAI service unavailable" },
      }),
    { times: 1 },
  );
  await ask("QPNM theory attendance");
  await p.getByText("OpenAI service unavailable").waitFor();
  assert.equal(await p.locator(".panel .source,.differences").count(), 0);
  assert.equal(await p.getByText("Saved example", { exact: true }).count(), 0);
  // Exercise a provider error carried by a successful HTTP response, as in the API.
  await p.route(
    "**/api/compare",
    (route) =>
      route.fulfill({
        json: ["clean", "poisoned", "protected"].map((mode) => ({
          mode,
          preview: false,
          scored: false,
          status: "error",
          error: "OpenAI service error (503)",
          calls: [{ attempted: true }],
          included: {},
          excluded: {},
          candidates: [],
          refs: [],
          reasons: [],
          refills: [],
          answer: "",
        })),
      }),
    { times: 1 },
  );
  await ask("QPNM hospital practical attendance");
  await p
    .locator(".protected .empty")
    .getByText("OpenAI service error (503)")
    .waitFor();
  assert.deepEqual(
    await p.locator(".sourceMode").allInnerTexts(),
    Array(3).fill("OpenAI error"),
  );
  assert.equal(await p.locator(".panel .source,.panel .answer").count(), 0);
  await ask(typo);
  await clarify();
  assert.equal(await p.getByText("OpenAI service error (503)").count(), 0);
  console.log(
    "Attendance Compare passed: both spellings, scope continuation, three independent panels, source page, eligibility, general rule, late fee response, visible stub failure.",
  );
}
