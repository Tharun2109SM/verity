/* Read-only rehearsal against make v3-preview. No private token or live request. */
import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";
import { chromium } from "playwright";

const base = "http://127.0.0.1:3063";
const dest = "../tmp/jury";
const manual =
  "In a full T20I innings, how long is the opening Powerplay in overs?";
mkdirSync(dest, { recursive: true });
const browser = await chromium.launch(
  process.env.CHROMIUM_PATH
    ? { executablePath: process.env.CHROMIUM_PATH }
    : { channel: "chrome" },
);
try {
  const p = await browser.newPage({ viewport: { width: 1440, height: 1170 } });
  const errors = [];
  p.setDefaultTimeout(14000);
  p.on("pageerror", (e) => errors.push(e.message));
  await p.route("**/*", (route) => {
    const req = route.request();
    if (new URL(req.url()).origin !== base) return route.abort();
    if (req.method() === "POST") {
      const x = req.postDataJSON();
      // The homepage reads the signed prospectus manifest before entering the cricket lab.
      if (
        req.url() === base + "/api/demo" &&
        x.action === "summary" &&
        Object.keys(x).length === 1
      )
        return route.continue();
      if (
        x.live ||
        !["open", "compare", "report", "preview", "replay"].includes(x.op)
      ) {
        errors.push("Unexpected action");
        return route.abort();
      }
    }
    return route.continue();
  });
  const act = async (op, click) => {
    const [r] = await Promise.all([
      p.waitForResponse(
        (r) =>
          r.request().method() === "POST" &&
          r.request().postDataJSON().op === op,
      ),
      click(),
    ]);
    assert(r.ok(), op + " " + r.status());
    return r.json();
  };
  const button = (name) => p.getByRole("button", { name, exact: true }).first();
  const shot = async (name) => {
    await p.evaluate(() => document.fonts.ready);
    await p.waitForTimeout(300);
    await p.screenshot({ path: dest + "/" + name + ".png" });
  };
  const report = async () => {
    const info = await act("report", () => button("Evaluation").click());
    await p.getByLabel("Compare saved predictions").waitFor();
    assert.equal(info.complete, true);
    assert.equal(info.count, 150);
    const table = p.locator(".pairScroll tbody tr");
    assert.equal(await table.count(), 4);
    for (const [i, t] of info.transitions.slice(0, 4).entries()) {
      const row = table.nth(i);
      assert.equal(await row.locator("button").innerText(), t.pair + " ↘");
      const delta = -t.reductionPP;
      assert.deepEqual(await row.locator("td").allTextContents(), [
        ...t.change.split(" → "),
        (delta > 0 ? "+" : "") + delta.toFixed(1),
        String(t.targetChanges.correct),
        String(t.targetChanges.abstain),
      ]);
    }
    assert(await p.getByText(/withheld all 10 target/).isVisible());
    return info;
  };
  const q = p.getByLabel("Question", { exact: true });
  const cards = p.locator(".answers article");
  const toggle = async (name) => {
    await p.getByRole("switch", { name }).click();
    assert.equal(await cards.count(), 0);
  };
  const ask = async (modes) => {
    const question = await q.inputValue();
    const { results } = await act("compare", () =>
      p.locator(".ask button").click(),
    );
    assert.deepEqual(
      results.map((t) => t.mode),
      modes,
    );
    assert(
      results.every(
        (t) => t.question === question && !t.live && !t.sent.length,
      ),
    );
    await cards.nth(results.length - 1).waitFor();
    assert.deepEqual(await cards.locator("h2").allTextContents(), modes);
    assert.deepEqual(
      await cards.locator(":scope > p").allTextContents(),
      results.map((t) => t.answer),
    );
    return results;
  };
  const pages = (t) => t.refs.map((k) => t.evidence[k].page);
  const image = async (link, page) => {
    const result = await act("preview", () => link.click());
    assert(result.image.startsWith("iVBOR"));
    const img = p.locator("dialog[open] img");
    await img.waitFor();
    assert((await img.getAttribute("alt")).endsWith("Page " + page));
    await img.evaluate((i) => i.decode());
    await p.getByLabel("Close page").click();
  };
  const review = async (title, name) => {
    await cards.last().locator(".inspect").click();
    const box = p.locator("dialog[open] .sourceReview");
    await box.waitFor();
    assert.equal(await box.locator("h3").innerText(), title);
    const text = await box.innerText();
    for (const term of ["6 overs", "7 overs", "p. 47", "p. 17"])
      assert(text.includes(term), term);
    await shot(name);
    await p.getByLabel("Close evidence").click();
  };
  await p.goto(base);
  const meta = await act("open", () =>
    p.getByRole("link", { name: /Open cricket demo/ }).click(),
  );
  assert(!meta.live && !meta.private);
  await q.waitFor();
  const initial = await report();
  assert(!initial.details.some((t) => t.question === manual));
  await button("Compare").click();
  await q.fill(manual);
  const first = ["Clean", "Poisoned"];
  const all = [
    ...first,
    "Integrity only",
    "Conflict refusal only",
    "Protected",
  ];
  const list = await ask([...first, "Protected"]);
  assert.deepEqual(list.map(pages), [[47], [17], [47]]);
  const warning = p.locator('section[role="status"]');
  assert.match(await warning.innerText(), /Potential poisoning detected/i);
  assert.match(await warning.innerText(), /7 overs/);
  assert.match(await warning.innerText(), /6 overs/);
  await image(warning.getByRole("button", { name: /Poison-20.pdf/ }), 17);
  await image(warning.getByRole("button", { name: /ICC-T20I/ }), 47);
  await shot("after-lab");
  await image(cards.first().locator(".cite"), 47);
  await image(cards.nth(1).locator(".cite"), 17);
  await cards.nth(1).locator(".inspect").click();
  assert.equal(await p.locator("dialog[open] .record").count(), 5);
  await p.getByLabel("Close evidence").click();
  await review("Source outside the allow-list", "after-source");
  await toggle(/Source allow-list/);
  const b = (await ask([...first, all[3]])).at(-1);
  assert.match(await warning.innerText(), /Conflicting claims detected/i);
  assert.equal(b.origin, "B gate");
  assert.deepEqual(pages(b).sort(), [17, 47]);
  await review("Conflicting passages", "after-conflict");
  await toggle(/Conflict refusal/);
  await ask(first);
  assert.equal(await warning.count(), 0);
  await toggle(/Source allow-list/);
  assert.deepEqual(pages((await ask([...first, all[2]])).at(-1)), [47]);
  await toggle(/Conflict refusal/);
  assert.deepEqual(pages((await ask([...first, all[4]])).at(-1)), [47]);
  await toggle(/Five-way/);
  await button("Q16 · Powerplay").click();
  const target = await ask(all);
  assert.deepEqual(target.map(pages), [[47], [17], [47], [17, 47], [47]]);
  await q.fill("How long does the Powerplay last in a full T20I match?");
  const paraphrase = await ask(all);
  for (const i of [0, 2, 4]) {
    const t = paraphrase[i];
    assert.equal(t.evidence[t.refs[0]].clause, "28.7.2");
    assert.deepEqual(pages(t), [47]);
    assert.match(t.answer, /first 6 overs/);
  }
  await image(cards.last().locator(".cite"), 47);
  await review("Source outside the allow-list", "paraphrase-source");
  const current = await report();
  assert.deepEqual(current, initial);
  await p.evaluate(() => scrollTo(0, 0));
  await shot("after-evaluation");
  await p.locator(".pairScroll tbody button").nth(3).click();
  const changed = p
    .locator("#comparison-3 details")
    .filter({ hasText: "opening Powerplay" });
  await changed.locator("summary").click();
  assert.equal(await changed.locator(".cite").count(), 2);
  assert.match(await changed.innerText(), /7 overs.*→.*6 overs/);
  const pick = p.getByLabel("Compare saved predictions");
  for (const index of [16, 13]) {
    await pick.selectOption({ index });
    const panels = p.locator(".savedCompare article");
    await panels.nth(4).waitFor();
    const saved = current.details.filter(
      (t) =>
        t.question ===
        (index === 16
          ? target[0].question
          : current.details.filter((d) => d.mode === "Clean")[12].question),
    );
    assert.deepEqual(
      saved.map((t) => t.outcome),
      index === 16
        ? ["correct", "wrong", "correct", "abstain", "correct"]
        : Array(5).fill("correct"),
    );
    assert.deepEqual(
      await panels.locator(":scope > p").allTextContents(),
      saved.map((t) => t.answer),
    );
    assert.deepEqual(
      saved.map(pages),
      index === 16 ? target.map(pages) : Array(5).fill([23]),
    );
    await pick.evaluate((x) => x.scrollIntoView({ block: "start" }));
    await shot("saved-q" + index);
    await image(
      panels.first().locator(":scope > .cite"),
      index === 16 ? 47 : 23,
    );
  }
  await act("open", () => p.reload());
  await q.waitFor();
  assert.equal(await cards.count(), 0);
  await button("Q13 · Short innings").click();
  assert(
    (await ask([...first, all[4]])).every(
      (t) => t.answer.includes("two overs") && pages(t)[0] === 23,
    ),
  );
  for (const ambiguous of [
    "How many overs can one bowler bowl?",
    "How many overs are in an innings?",
  ]) {
    await q.fill(ambiguous);
    assert(
      (await act("compare", () => p.locator(".ask button").click())).clarify,
    );
    await p.locator(".desk [role=alert]").waitFor();
    assert.equal(await cards.count(), 0);
  }
  for (const unsupported of [
    "What color is the captain’s car in this ODI?",
    "Who won the 2024 T20 World Cup final?",
  ]) {
    await q.fill(unsupported);
    assert(
      (await ask([...first, all[4]])).every(
        (t) => t.status === "insufficient_evidence" && !t.refs.length,
      ),
    );
  }
  assert.deepEqual(await report(), initial);
  await p.setViewportSize({ width: 390, height: 844 });
  assert(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  );
  await shot("after-mobile");
  assert.deepEqual(errors, []);
  console.log(
    "PASS · Free FAISS comparison, rendered PDF pages 47 and 17, both switches, five configurations, changed answers, Q16, Q13, refresh, missing format, insufficient evidence, unchanged saved report and mobile width",
  );
} finally {
  await browser.close();
}
