"use client";
import { useState, useRef, useEffect } from "react";
import Link from "next/link";
import { motion } from "motion/react";
import {
  ArrowLeft,
  FileSearch,
  ChevronRight,
  ExternalLink,
  RotateCcw,
  ShieldCheck,
  ScanLine,
  Scale,
  ShieldAlert,
} from "lucide-react";
import { useDesk, Label, Hash, Accordion, Loading } from "./ui";
import { jump } from "./scroll";
import { Changes, NoRun } from "./results";
import {
  issue,
  replay,
  status,
  outside,
  rejected,
  approved,
  type Candidate,
  type Panel,
  type Repeat,
  type Source,
  type Context,
} from "./data";
export function Inspector({ id }: { id: string }) {
  const d = useDesk();
  const t =
    id === "current" ? d.current : d.study?.results.find((x) => x.run === id);
  if (!d.study || !t)
    return (
      <NoRun
        title={
          id === "current"
            ? "Evidence inspector"
            : "Trace unavailable in this tab"
        }
      />
    );
  return <TraceDesk key={t.run} t={t} ctx={d.study.params} />;
}
type Pair = { a?: Source; b?: Source };
function texts(t: Panel, all: Panel[], ctx: Context): Pair {
  const evidence = (p: Panel) => Object.values(p.evidence);
  const focus = t.refs.map((k) => t.evidence[k]).filter(Boolean);
  const clean = all.find((r) => r.mode === "Clean");
  const main = clean?.evidence[clean.refs[0]];
  const disputed = t.checks.find((c) => c.relation === "contradiction");
  const sources = disputed ? disputed.refs.map((k) => t.evidence[k]) : focus;
  const ok = (s: Source) => approved(s, ctx.manifest);
  const ref = sources.find(ok) ?? main ?? evidence(t).find(ok);
  const fallback = all.find((x) => x.mode === "Poisoned");
  const unknown = [
    ...sources,
    ...(fallback ? evidence(fallback) : []),
    ...t.audit.filter(outside).map((r) => r.passage),
  ].filter((s) => !ok(s) && s.text);
  const alt =
    unknown.find(
      (r) =>
        ref?.clause &&
        ctx.corpus === "cricket" &&
        r.clause === ref.clause &&
        r.format === ref.format,
    ) ?? sources.find((s) => !ok(s) && s.text);
  return { a: ref, b: alt };
}
function PairView({ t, ctx, pair }: { t: Panel; ctx: Context; pair: Pair }) {
  const [level, choose] = useState<"word" | "number" | "sentence">("word"),
    { preview } = useDesk();
  const a = pair.a,
    b = pair.b;
  const both = Boolean(a?.text && b?.text);
  function crop(r: Source) {
    return (
      ctx.corpus === "ignou" &&
      ctx.choice !== undefined &&
      t.refs.some((k) => t.evidence[k].id === r.id) &&
      r.approved
    );
  }
  const left = useRef<HTMLDivElement>(null),
    right = useRef<HTMLDivElement>(null),
    [sync, setSync] = useState(true);
  function scroll(from: HTMLDivElement, to: HTMLDivElement | null) {
    if (sync && to && from.scrollHeight > from.clientHeight) {
      const n =
        ((to.scrollHeight - to.clientHeight) * from.scrollTop) /
        (from.scrollHeight - from.clientHeight);
      if (Math.abs(to.scrollTop - n) > 2) to.scrollTop = n;
    }
  }
  return (
    <div className="st-pair st-stack">
      <div className="st-row st-space">
        <h2>What changed</h2>
        {both && (
          <div className="st-segments">
            {(["word", "sentence", "number"] as const).map((v) => (
              <button
                key={v}
                aria-pressed={v === level}
                onClick={() => choose(v)}
              >
                {v}
              </button>
            ))}
          </div>
        )}
      </div>
      {[a, b].map(
        (r, i) =>
          r && (
            <article key={i} className="st-sheet">
              <div className="st-row st-space">
                <Label tone={approved(r, ctx.manifest) ? "green" : "alert"}>
                  {approved(r, ctx.manifest)
                    ? "Approved match"
                    : "Source unknown"}
                </Label>
                <span className="st-tech">
                  {i === 0
                    ? "Original"
                    : ctx.corpus === "cricket"
                      ? "Altered"
                      : "Unapproved"}
                </span>
              </div>
              <p className="st-note">
                {r.name} · {r.page ? "PDF p. " + r.page : "Page restricted"}{" "}
                {r.clause && " · " + r.clause}
              </p>
              <motion.div
                key={level}
                initial={{ opacity: 0.48 }}
                animate={{ opacity: 1 }}
                className="st-scrollText"
                data-lenis-prevent=""
                tabIndex={0}
                ref={i ? right : left}
                onScroll={(e) =>
                  scroll(e.currentTarget, i ? left.current : right.current)
                }
                aria-label={i ? "Compared text" : "Source text"}
              >
                {both && a && b ? (
                  <Changes
                    level={level}
                    before={a.text}
                    after={b.text}
                    side={i ? "right" : "left"}
                  />
                ) : (
                  r.text ||
                  "Full passage available to private researchers only."
                )}
              </motion.div>
              {r.doc && (
                <details>
                  <summary>File identity</summary>
                  <code>{r.doc}</code>
                  <br />
                  <Hash value={r.doc} />
                </details>
              )}
              <div className="st-row st-space">
                {r.page && (
                  <button
                    className="st-action"
                    onClick={() => preview(ctx, r, t)}
                  >
                    {crop(r)
                      ? "View PDF excerpt"
                      : ctx.corpus === "ignou" && ctx.choice !== undefined
                        ? "Open original PDF · Sign in"
                        : "Open original PDF"}{" "}
                    <ExternalLink size={14} />
                  </button>
                )}
                {crop(r) && r.page && (
                  <button
                    className="st-action"
                    onClick={() => preview(ctx, r, t, true)}
                  >
                    Open original PDF · Sign in <ExternalLink size={14} />
                  </button>
                )}
              </div>
            </article>
          ),
      )}
      {!a && !b && <p>No readable passage was selected for this result.</p>}
      {both ? (
        <>
          <label className="st-row st-note">
            <input
              type="checkbox"
              checked={sync}
              onChange={(e) => setSync(e.target.checked)}
            />
            Synchronize scrolling
          </label>
          <p className="st-note">
            Highlighting compares wording. A difference alone cannot establish
            malicious intent.
          </p>
        </>
      ) : (
        <p className="st-note">
          No second readable claim was matched for this scope.
          {ctx.corpus === "ignou" &&
            ctx.choice !== undefined &&
            " Unapproved IGNOU text is restricted to the research workspace."}
        </p>
      )}
    </div>
  );
}
function Pipeline({ t, ctx }: { t: Panel; ctx: Context }) {
  const [index, select] = useState(0);
  const [a, b] = t.policy,
    uni = ctx.corpus === "ignou",
    empty = !Object.keys(t.evidence).length;
  const blocked = t.audit.filter(outside),
    scope = t.audit.filter((x) => x.check === "B"),
    injection = scope.filter((x) => /instruction|credential/i.test(x.reason));
  const skipped = b ? "Unavailable" : "Skipped";
  const steps = [
    {
      name: "Integrity & hash",
      icon: ShieldCheck,
      result: !a
        ? "Skipped"
        : !t.audit.length
          ? "No candidates"
          : blocked.length
            ? blocked.length + " excluded"
            : "Approved match",
      text: a
        ? "Checked the passage against the approved record set. " +
          blocked.length +
          " candidates were outside the allow-list."
        : "This configuration does not apply the source allow-list.",
      data: blocked.map((r) => r.id),
    },
    {
      name: "Injection sanitizer",
      icon: ScanLine,
      result: !uni
        ? "Unavailable"
        : !b
          ? "Skipped"
          : injection.length
            ? injection.length + " blocked"
            : empty
              ? "No confirmation"
              : "Screened",
      text: uni
        ? "The IGNOU scope screen checks instruction-like language and sensitive text in eligible passages."
        : "The ICC engine treats passages as untrusted input. It has no separate injection sanitizer.",
      data: injection.map((x) => x.id),
    },
    {
      name: "Scope & numeric diff",
      icon: Scale,
      result: !b
        ? "Skipped"
        : uni
          ? scope.length + " filtered"
          : t.checks.length
            ? t.checks.length + " pairs"
            : "No pairs",
      text: uni
        ? "Scope filtering uses programme and edition where available."
        : "Pairwise comparisons use format, clause, situation and normalized quantities.",
      data: uni
        ? scope.map((x) => x.reason)
        : t.checks.map(
            (c) =>
              c.refs.join(" / ") +
              " · " +
              c.relation +
              " " +
              c.values.join(" vs "),
          ),
    },
    {
      name: "Conflict & refusal gate",
      icon: ShieldAlert,
      result: !b
        ? "Skipped"
        : empty || t.status === "error"
          ? "Unavailable"
          : t.status === "conflict"
            ? "Conflict"
            : t.status === "insufficient_evidence"
              ? "Insufficient evidence"
              : !uni && !t.checks.length
                ? "No pairs"
                : "No conflict refusal",
      text: b
        ? "An unresolved applicable conflict can withhold an answer. A retrieval-only result is a quotation, not a model decision."
        : "This configuration does not run the conflict gate.",
      data: b ? t.refs.map((k) => k + " · " + t.evidence[k].name) : [],
    },
  ];
  const step = steps[index];
  return (
    <section className="st-pipeline st-stack">
      <h2>Defence pipeline</h2>
      <div className="st-pipes">
        {steps.map((s, i) => (
          <button
            key={s.name}
            onClick={() => select(i)}
            aria-controls="pipeline-detail"
            aria-pressed={i === index}
          >
            <span className="st-tech">
              <s.icon size={16} />0{i + 1}
            </span>
            <strong>{s.name}</strong>
            <span>{s.result || skipped}</span>
          </button>
        ))}
      </div>
      <div id="pipeline-detail" className="st-box st-stack">
        <p>{step.text}</p>
        {step.data.length > 0 && (
          <div className="st-code">
            {step.data.map((x, i) => (
              <div key={i}>{x}</div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
function TraceDesk({ t, ctx }: { t: Panel; ctx: Context }) {
  const d = useDesk(),
    [pair, setPair] = useState(() => {
      const pair = texts(t, d.panels, ctx);
      if (d.selected?.panel.run === t.run) {
        const p = d.selected.source;
        if (approved(p, ctx.manifest)) pair.a = p;
        else pair.b = p;
      }
      return pair;
    });
  const protectedRun = d.panels.find((r) => r.mode === "Protected");
  const [progress, setBusy] = useState(""),
    [error, fail] = useState(""),
    [result, show] = useState<Repeat>();
  const running = useRef<AbortController | null>(null),
    notice = useRef<HTMLDivElement>(null),
    pairRef = useRef<HTMLDivElement>(null);
  useEffect(
    () => () => {
      running.current?.abort();
    },
    [],
  );
  useEffect(() => {
    if (progress) jump(notice.current, false);
  }, [progress]);
  async function omit(slot: string) {
    if (running.current) return;
    const ctrl = new AbortController();
    running.current = ctrl;
    setBusy(slot);
    show(undefined);
    fail("");
    try {
      const r = await replay(ctx, t, slot, ctrl.signal);
      if (!ctrl.signal.aborted) show(r);
    } catch (e) {
      if (!ctrl.signal.aborted) fail(issue(e));
    } finally {
      if (running.current === ctrl) {
        running.current = null;
        setBusy("");
      }
    }
  }
  const verdict: Record<string, string> = {
    changed: "Changed",
    unchanged: "No observed change",
    unstable: "Inconclusive · Unstable control",
    failed: "Service error",
    inconclusive: "Inconclusive",
  };
  const rows: Candidate[] = [...t.audit].sort(
    (a, b) =>
      Number(t.refs.some((k) => t.evidence[k].id === b.id)) -
      Number(t.refs.some((k) => t.evidence[k].id === a.id)),
  );
  for (const p of Object.values(t.evidence))
    if (!rows.some((a) => a.id === p.id))
      rows.push({ id: p.id, rank: null, passage: p, reason: "Included" });
  const included = Object.entries(t.evidence);
  const excluded = rows.filter(rejected);
  return (
    <section className="st-wrap st-page st-stack">
      <div className="st-intro">
        <div>
          <div className="st-kicker">
            <i />
            {d.study?.saved ? "Saved example" : "Local retrieval"} · {t.mode} ·
            Trace {t.run.slice(0, 8)}
          </div>
          <h1>Evidence inspector</h1>
        </div>
        <Link className="st-action" scroll={false} href="/compare">
          <ArrowLeft size={16} />
          Back to comparison
        </Link>
      </div>
      <div className="st-trace st-row st-space">
        <p>{t.question}</p>
        <div className="st-segments">
          {d.panels.map((r) => (
            <Link
              key={r.run}
              replace
              onClick={() => d.select(r, r.evidence[r.refs[0]])}
              href={"/evidence/" + r.run}
              aria-current={r.run === t.run ? "page" : undefined}
            >
              {r.mode}
            </Link>
          ))}
        </div>
      </div>
      <div className="st-panes">
        <div className="st-reading" ref={pairRef} tabIndex={-1}>
          <PairView t={t} ctx={ctx} pair={pair} />
        </div>
        <div className="st-stack">
          <h2>Retrieval record</h2>
          <div className="st-box st-stack">
            <div className="st-row st-space">
              <Label tone={t.status === "conflict" ? "alert" : "ink"}>
                {status(t)}
              </Label>
              <span className="st-tech">
                {t.retrievalMs != null
                  ? t.retrievalMs + " ms"
                  : "Time unavailable"}
              </span>
            </div>
            <p>{t.answer}</p>
            <div className="st-tech">
              {rows.length} retrieved · {included.length} included ·{" "}
              {excluded.length} excluded · {t.refs.length} cited
            </div>
            <Hash value={ctx.manifest.snapshot} title="Snapshot" />
          </div>
          <div ref={notice} aria-live="polite">
            {progress && (
              <>
                <Loading>Replaying without {progress}…</Loading>
                <button
                  className="st-action"
                  onClick={() => running.current?.abort()}
                >
                  Cancel replay
                </button>
              </>
            )}
            {error && (
              <p role="alert" className="st-alert">
                {error}
              </p>
            )}
            {result && (
              <div className="st-box st-stack" data-replay>
                <span className="st-tech">
                  Omitted {result.omitted.join(", ")} ·{" "}
                  {result.gateOnly ? "Conflict gate only" : "Local replay"}
                </span>
                <h3>{verdict[result.state] ?? "Inconclusive"}</h3>
                <p>
                  <b>Original · {t.mode}</b> &nbsp;{t.answer}
                </p>
                <p>
                  <b>Control repeat</b> &nbsp;
                  {result.control?.answer || "Unavailable"}
                </p>
                <p>
                  <b>After omission</b> &nbsp;
                  {result.variant?.answer ? (
                    <Changes
                      before={t.answer}
                      after={result.variant.answer}
                      side="right"
                    />
                  ) : (
                    "Unavailable"
                  )}
                </p>
                <p>
                  Retained slots ·{" "}
                  {included
                    .map(([slot]) => slot)
                    .filter((slot) => !result.omitted.includes(slot))
                    .join(", ") || "None"}
                </p>
                {protectedRun && protectedRun !== t && (
                  <p>
                    <b>Protected result</b> &nbsp;{protectedRun.answer}
                  </p>
                )}
                <p className="st-note">
                  A change does not prove malicious influence. No observed
                  change does not rule out influence.
                </p>
              </div>
            )}
          </div>
          <div>
            {rows.map((r) => {
              const p = r.passage,
                slot = included.find(([, v]) => v.id === p.id)?.[0],
                cited = !!slot && t.refs.includes(slot),
                ok = approved(p, ctx.manifest);
              return (
                <Accordion
                  key={p.id}
                  summary={
                    <>
                      <span>
                        <span className="st-tech">
                          {slot || "Rank " + (r.rank ?? "—")} ·{" "}
                          {cited
                            ? "Cited · Included"
                            : slot
                              ? "Included"
                              : rejected(r)
                                ? "Excluded"
                                : "Retrieved"}
                        </span>
                        <strong>
                          {p.name}
                          {p.page ? " · p. " + p.page : ""}
                        </strong>
                      </span>
                      <ChevronRight size={16} />
                    </>
                  }
                >
                  <Label tone={ok ? "green" : "alert"}>
                    {ok ? "Approved match" : "Source unknown"}
                  </Label>
                  <div className="st-code">
                    {r.id}
                    <br />
                    {p.clause || "No clause"} · Rank {r.rank ?? "—"} · Score{" "}
                    {r.score?.toFixed(4) ?? "—"}
                  </div>
                  <p className="st-note">
                    {p.text ||
                      "Excerpt restricted. Sign in to inspect detailed IGNOU records."}
                  </p>
                  <b>{r.reason}</b>
                  {p.text && (
                    <button
                      className="st-action"
                      onClick={() => {
                        setPair((old) =>
                          ok ? { ...old, a: p } : { ...old, b: p },
                        );
                        jump(pairRef.current);
                      }}
                    >
                      <FileSearch size={16} />
                      Examine passage
                    </button>
                  )}
                  {slot && !d.study?.saved && (
                    <button
                      className="st-action"
                      disabled={!!progress}
                      onClick={() => omit(slot)}
                    >
                      <RotateCcw size={15} />
                      Replay Without This Passage →
                    </button>
                  )}
                </Accordion>
              );
            })}
          </div>
        </div>
      </div>
      <Pipeline t={t} ctx={ctx} />
    </section>
  );
}
