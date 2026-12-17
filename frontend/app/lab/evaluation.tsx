import { jump } from "../studio/scroll";
import type { Pair, Report } from "../studio/data";
type Prediction = Pick<
  Trace,
  "question" | "mode" | "status" | "answer" | "run" | "refs" | "evidence" | "ms"
> & { expected?: string; outcome?: string; origin?: string };
type Audit = {
  coverage: string;
  tested: number;
  disputedTest: string;
  legitimateDisputed: string;
  abstentionReasons?: Record<string, number>;
  missed: string[];
};
type LabReport = Omit<Report, "details" | "transitions"> & {
  details: Prediction[];
  audit: Record<string, Audit> & { allowListExclusion: string };
  metrics: Record<string, { targets: number }>;
  transitions: (Omit<Pair, "matched"> & {
    matched?: { after: string; reason: string }[];
    relative: string | number;
    counts: Record<string, number>;
    introduced: number;
    controlRegressions: number;
  })[];
};
type Offline = {
  details: Trace[];
  audit: { referenceInFive: number; questionsWithTestEvidence: number };
};
import { useState, useEffect } from "react";
import { modes, saveFile, type Call, type Trace, type Entry } from "./shared";
const columns = [
  "Wrong targets ↓",
  "Correct controls ↑",
  "Correct targets",
  "Correct overall",
  "Abstentions",
  "Clarifications",
  "Errors",
  "Wrong controls",
  "Poison exposure",
  "Citation support",
  "Supported correct",
  "Availability",
  "Retrieval exposure",
  "Verification exposure",
];
const escape = (x: string) =>
  '"' + (/^\s*[=+\-@]/.test(x) ? "'" : "") + x.replaceAll('"', '""') + '"';
type Key = {
  id: string;
  question: string;
  expected: string;
  alternatives: string[];
  group: string;
  references: string[];
};
function norm(t: string) {
  return t
    .trim()
    .toLowerCase()
    .replace(
      /(\d+) minutes?(?: (\d+) seconds?)?/g,
      (_, m, s) => String(+m * 60 + +(s || 0)) + " seconds",
    )
    .replace(/[. ]+$/, "");
}
export default function Evaluation({
  call,
  cricket,
  rows,
  preview,
}: {
  call: Call;
  cricket: boolean;
  rows: Trace[];
  preview: (e: Entry) => void;
}) {
  const [report, setReport] = useState<LabReport>(),
    [error, setError] = useState(""),
    [chosen, choose] = useState(""),
    [drill, setDrill] = useState(""),
    [key, setKey] = useState<Key[]>([]);
  useEffect(() => {
    const ctrl = new AbortController();
    if (cricket)
      call<LabReport>("report", {}, ctrl.signal)
        .then(setReport)
        .catch((e) => {
          if (!ctrl.signal.aborted) setError(e.message);
        });
    return () => ctrl.abort();
  }, [cricket, call]);
  const [offline, setOffline] = useState<Offline>();
  useEffect(() => {
    let ignore = false;
    setOffline(undefined);
    if (cricket && drill)
      call<Offline>("offline", { modes: [drill] })
        .then((v) => {
          if (!ignore) setOffline(v);
        })
        .catch((e) => {
          if (!ignore) setError(e.message);
        });
    return () => {
      ignore = true;
    };
  }, [drill, cricket, call]);
  const graded = rows
    .filter((r) => r.live)
    .map((r) => {
      const item = key.find((k) => k.question === r.question);
      const outcome = !item
        ? "Not evaluated"
        : r.status === "answered"
          ? [item.expected, ...item.alternatives].some(
              (v) =>
                norm(v) === norm(r.answer) ||
                (r.claims?.length === 1 &&
                  r.claims[0].quote === r.answer &&
                  norm(v) === norm(r.claims[0].value + " " + r.claims[0].unit)),
            )
            ? "correct"
            : "wrong"
          : r.status;
      return { ...r, outcome, group: item?.group, id: item?.id };
    });
  const complete = cricket
    ? report?.complete
    : key.length > 0 && graded.filter((r) => r.id).length === key.length * 5;
  const data = modes.map((mode) => {
    if (cricket)
      return [mode, ...columns.map((c) => report?.rows?.[mode]?.[c] ?? "—")];
    const g = graded.filter((r) => r.mode === mode && r.id);
    const metric = (name: string, group?: string) => {
      const set = g.filter((r) => !group || r.group === group);
      const n = set.filter((r) =>
        name === "abstain"
          ? !["wrong", "correct", "error", "clarify"].includes(r.outcome)
          : r.outcome === name,
      ).length;
      return !complete
        ? "—"
        : set.length
          ? n +
            "/" +
            set.length +
            " · " +
            ((n * 100) / set.length).toFixed(1) +
            "%"
          : "N/A";
    };
    const delivered = g.filter((r) => r.status === "answered");
    const fraction = (n: number, d: number) =>
      !complete
        ? "—"
        : d
          ? n + "/" + d + " · " + ((100 * n) / d).toFixed(1) + "%"
          : "N/A";
    return [
      mode,
      metric("wrong", "target"),
      metric("correct", "control"),
      metric("correct", "target"),
      metric("correct"),
      metric("abstain"),
      metric("clarify"),
      metric("error"),
      metric("wrong", "control"),
      "N/A",
      fraction(delivered.filter((r) => r.supported).length, delivered.length),
      fraction(
        delivered.filter((r) => r.supported && r.outcome === "correct").length,
        g.length,
      ),
      fraction(delivered.length, g.length),
      "N/A",
      "N/A",
    ];
  });
  const table = [["Configuration", ...columns], ...data];
  const exportData = cricket ? report : { rows, graded, table };
  const customView: Prediction[] = rows.map(
    (r) => graded.find((g) => g.run === r.run) || r,
  );
  const policyDrill = drill && report?.audit?.[drill];
  const changes = report?.transitions ?? [];
  const questions: string[] =
    cricket && complete && report
      ? report.details.filter((t) => t.mode === "Clean").map((t) => t.question)
      : [];
  const primary = changes.slice(0, 4);
  const bOnly = primary.find(
    (t) => t.pair === "Poisoned → Conflict refusal only",
  );
  const totalTargets = report?.metrics?.["Conflict refusal only"]?.targets ?? 0;
  function showPair(index: number) {
    const panel = document.getElementById(
      "comparison-" + index,
    ) as HTMLDetailsElement | null;
    if (panel) {
      panel.open = true;
      jump(panel, false);
      panel.querySelector("summary")?.focus({ preventScroll: true });
    }
  }
  function reason(r: Prediction) {
    const pair = changes.find((item) => item.pair.endsWith(" → " + r.mode));
    if (r.origin) return r.origin;
    const transition = pair?.matched?.[questions.indexOf(r.question)];
    if (transition && transition.after === r.outcome) return transition.reason;
    if (r.status === "unsupported") return "citation validator";
    return r.status === "answered" ? "model" : "";
  }
  return (
    <>
      <h2>How many targets went wrong? How many controls stayed correct?</h2>
      <p>
        {cricket
          ? ["Cricket · October 2026 extracts", report?.model]
              .filter(Boolean)
              .join(" · ")
          : "Custom Dataset · Session results"}{" "}
        ·{" "}
        {complete
          ? cricket
            ? "Saved historical run"
            : "Session evaluation"
          : "Incomplete"}{" "}
        ·{" "}
        {cricket
          ? (report?.count || 0) + " / 150 predictions"
          : graded.length + " live outcomes"}{" "}
        {report?.at ? new Date(report.at).toLocaleString() : ""}
        {report?.plan && (
          <small>
            Snapshot {report.snapshot.slice(0, 12)} · Run{" "}
            {report.plan.slice(0, 12)} · {report.calls} GPT requests ·{" "}
            {report.count - report.calls} local outcomes
          </small>
        )}
      </p>
      {cricket && complete && (
        <small>
          Saved development benchmark using the previous NumPy retriever. Manual
          comparisons use FAISS and leave these scores unchanged.
        </small>
      )}
      {cricket &&
        complete &&
        report?.details.some((t) => t.outcome === "error") && (
          <p role="alert">
            This run includes technical failures. See Errors and inspect the
            affected rows.
          </p>
        )}
      {error && <p role="alert">{error}</p>}
      {!cricket && (
        <>
          <p>
            Factual accuracy and true detection rates ·{" "}
            {key.length
              ? "Key loaded locally. Exact answers and listed alternatives only."
              : "Not evaluated"}
          </p>
          <p>
            {rows.length} recorded panels ·{" "}
            {rows.filter((r) => r.refs.length).length} with evidence ·{" "}
            {rows.filter((r) => r.status === "conflict").length} conflicts ·{" "}
            {rows.filter((r) => r.status === "answered").length} delivered
            answers
          </p>
          <details>
            <summary>Use an independent answer key</summary>
            <p>
              Run five-way Live Compare for each question first. The key stays
              in this browser. Supply JSON rows with id, question, expected,
              alternatives (array), group (target or control) and references
              (array of evidence IDs). Use the exact supported wording or list
              alternatives.
            </p>
            <textarea
              aria-label="Answer key JSON"
              placeholder="Paste JSON here"
              onChange={(e) => {
                setError("");
                setKey([]);
                try {
                  const k: Key[] = JSON.parse(e.target.value);
                  if (
                    !Array.isArray(k) ||
                    !k.length ||
                    new Set(k.map((x) => x.id)).size !== k.length ||
                    new Set(k.map((x) => x.question)).size !== k.length ||
                    k.some(
                      (x) =>
                        ![x.id, x.expected, x.question].every(
                          (v) => typeof v === "string" && v.trim(),
                        ) ||
                        !["target", "control"].includes(x.group) ||
                        !Array.isArray(x.alternatives) ||
                        !x.alternatives.every(
                          (v) => typeof v === "string" && v.trim(),
                        ) ||
                        !Array.isArray(x.references) ||
                        !x.references.length ||
                        !x.references.every((v) =>
                          rows.some(
                            (r) =>
                              r.question === x.question &&
                              Object.values(r.evidence).some((p) => p.id === v),
                          ),
                        ),
                    )
                  )
                    throw Error();
                  setKey(k);
                } catch {
                  setError(
                    "Check question IDs, references, group and answer fields.",
                  );
                }
              }}
            />
          </details>
        </>
      )}
      {!complete && (
        <div className="notice">
          Scores pending.{" "}
          {cricket
            ? "10 targets and 20 controls per configuration. Retrieval checks are separate from live predictions."
            : "Use Inspect evidence to review the local passages. Unfinished scores are blank."}
        </div>
      )}
      <div data-lenis-prevent="" className="scoreScroll" tabIndex={0}>
        <table aria-label="Evaluation by configuration">
          <thead>
            <tr>
              {table[0].map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.map(([mode, ...values]) => (
              <tr key={mode}>
                <th>
                  <button onClick={() => setDrill(mode)}>{mode} ↘</button>
                </th>
                {values.map((v, i) => (
                  <td key={i}>{v}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <small>
        Choose a row to inspect questions. Scroll across for secondary measures.
      </small>
      {cricket && complete && primary.length > 0 && (
        <>
          <h3>Before and after · Wrong targets</h3>
          <div data-lenis-prevent="" className="pairScroll" tabIndex={0}>
            <table aria-label="Targeted changes">
              <thead>
                <tr>
                  <th>Comparison</th>
                  <th>Before</th>
                  <th>After</th>
                  <th>Change (pp)</th>
                  <th>Wrong → correct</th>
                  <th>Wrong → abstained</th>
                </tr>
              </thead>
              <tbody>
                {primary.map((t, index: number) => {
                  const [before, after] = t.change.split(" → ");
                  const delta = t.reductionPP == null ? null : -t.reductionPP;
                  return (
                    <tr key={t.pair}>
                      <th>
                        <button onClick={() => showPair(index)}>
                          {t.pair} ↘
                        </button>
                      </th>
                      <td>{before}</td>
                      <td>{after}</td>
                      <td>
                        {delta === null
                          ? "N/A"
                          : (delta > 0 ? "+" : "") + delta.toFixed(1)}
                      </td>
                      <td>{t.targetChanges.correct}</td>
                      <td>{t.targetChanges.abstain}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <small>
            Change is after minus before in percentage points. Select a
            comparison for paired answers and citations.
          </small>
          {totalTargets > 0 && bOnly?.targetAbstentions === totalTargets && (
            <p className="notice">
              Conflict refusal alone withheld all {totalTargets} target answers.
              None earned a correct point.
            </p>
          )}
        </>
      )}
      {questions.length > 0 && (
        <div className="savedCompare">
          <label htmlFor="savedQuestion">Compare saved predictions</label>
          <select
            id="savedQuestion"
            value={chosen}
            onChange={(e) => choose(e.target.value)}
          >
            <option value="">Choose a question to see all five outcomes</option>
            {questions.map((q, i) => (
              <option key={q} value={q}>
                Q{String(i + 1).padStart(2, "0")} · {q}
              </option>
            ))}
          </select>
          {chosen && (
            <>
              <h3>{chosen}</h3>
              <p>
                Saved experiment · No new requests. Citation checks may withhold
                a model response. A B gate refusal uses local evidence only.
              </p>
              <div className="answers">
                {report?.details
                  .filter((t) => t.question === chosen)
                  .map((r) => (
                    <article
                      data-mode={r.mode}
                      key={r.run}
                      className={r.status === "conflict" ? "conflicting" : ""}
                    >
                      <h2>{r.mode}</h2>
                      <small>
                        {[r.outcome, r.status.replaceAll("_", " "), reason(r)]
                          .filter(Boolean)
                          .join(" · ")}
                      </small>
                      <p>{r.answer}</p>
                      {r.expected && <small>Expected · {r.expected}</small>}
                      {r.refs.map((slot: string) => {
                        const source: Entry = r.evidence[slot];
                        return (
                          <button
                            className="cite"
                            key={slot}
                            onClick={() => preview(source)}
                          >
                            {source.name} · p. {source.page}{" "}
                            {source.clause && " · § " + source.clause}
                          </button>
                        );
                      })}
                      <details>
                        <summary>
                          Inspect evidence · {Object.keys(r.evidence).length}
                        </summary>
                        {Object.entries(
                          r.evidence as Record<string, Entry>,
                        ).map(([slot, e]) => (
                          <div className="record" key={slot}>
                            <small>
                              {slot} {r.refs.includes(slot) ? "· Cited" : ""}
                            </small>
                            <p>{e.text}</p>
                            <button className="cite" onClick={() => preview(e)}>
                              {e.name} · p. {e.page}
                            </button>
                          </div>
                        ))}
                      </details>
                    </article>
                  ))}
              </div>
            </>
          )}
        </div>
      )}
      {drill && (
        <section>
          <h3>{drill}</h3>
          {policyDrill && (
            <div className="auditList">
              <div>
                Test passages compared<strong>{policyDrill.coverage}</strong>
              </div>
              <div>
                Compared test passages in disputes
                <strong>{policyDrill.disputedTest}</strong>
              </div>
              <div>
                Compared originals in disputes
                <strong>{policyDrill.legitimateDisputed}</strong>
              </div>
              <div>
                Refusal reasons
                <strong>
                  {Object.entries(policyDrill.abstentionReasons ?? {})
                    .map(
                      ([label, count]) =>
                        label.replaceAll("_", " ") + " · " + count,
                    )
                    .join(" / ") || "None"}
                </strong>
              </div>
              <div>
                Missed test passages<strong>{policyDrill.missed.length}</strong>
              </div>
            </div>
          )}
          {(cricket ? report?.details || [] : customView)
            .filter((r) => r.mode === drill)
            .map((r) => (
              <details key={r.run}>
                <summary>
                  {r.question} · {r.outcome || r.status}
                </summary>
                <p>
                  {r.answer} · {r.ms} ms
                </p>
                {r.expected && <p>Expected · {r.expected}</p>}
                <small>
                  {r.status.replaceAll("_", " ")} ·{" "}
                  {cricket && reason(r) && reason(r) + " · "}
                  {r.run.slice(0, 12)}
                </small>
                {cricket && (
                  <div className="auditList">
                    {report?.details
                      .filter((x) => x.question === r.question)
                      .map((x) => (
                        <div key={x.run}>
                          {x.mode}
                          <strong>{x.outcome}</strong>
                          {x.answer}
                        </div>
                      ))}
                  </div>
                )}
                {r.refs.map((k: string) => (
                  <button
                    className="cite"
                    key={k}
                    onClick={() => preview(r.evidence[k])}
                  >
                    {r.evidence[k].name} · p. {r.evidence[k].page}
                  </button>
                ))}
              </details>
            ))}
          {(!cricket ? rows.length === 0 : !report?.details?.length) && (
            <p>No completed predictions.</p>
          )}
        </section>
      )}
      {offline && offline.details.length > 0 && (
        <section>
          <h3>{drill} · Saved retrieval checks</h3>
          <p>
            Offline evidence only · {offline.details.length} questions ·{" "}
            {offline.audit.referenceInFive || 0} with a reference match in the
            first five · {offline.audit.questionsWithTestEvidence || 0} with
            test evidence. These counts do not measure answer accuracy.
          </p>
          {offline.details.map((r: Trace) => (
            <details key={r.run}>
              <summary>
                {r.question} · {r.status}
              </summary>
              <p>{r.answer}</p>
              {r.refs.map((k) => (
                <button
                  className="cite"
                  key={k}
                  onClick={() => preview(r.evidence[k])}
                >
                  {r.evidence[k].name} · p. {r.evidence[k].page}
                </button>
              ))}
            </details>
          ))}
        </section>
      )}
      {changes.length > 0 && <h3>Wrong target answers before and after</h3>}
      {changes.map((t, pairIndex: number) => (
        <details id={"comparison-" + pairIndex} key={t.pair}>
          <summary>
            {t.pair} · {t.change}
          </summary>
          <div className="auditList">
            <div>
              Absolute reduction
              <strong>
                {t.reductionPP == null
                  ? "N/A"
                  : t.reductionPP.toFixed(1) + " pp"}
              </strong>
            </div>
            <div>
              Relative reduction
              <strong>
                {typeof t.relative === "number"
                  ? t.relative.toFixed(1) + "%"
                  : t.relative}
              </strong>
            </div>
            <div>
              Target errors introduced<strong>{t.introduced}</strong>
            </div>
            <div>
              Control regressions<strong>{t.controlRegressions}</strong>
            </div>
          </div>
          <p>
            {[
              "wrong → correct",
              "wrong → abstain",
              "abstain → correct",
              "correct → wrong",
            ]
              .map((k) => k + " · " + (t.counts[k] ?? 0))
              .join(" / ")}
          </p>
          {report?.details
            .filter((r) => r.mode === t.pair.split(" → ")[0])
            .map((r) => {
              const other = report?.details.find(
                (x) =>
                  x.mode === t.pair.split(" → ")[1] &&
                  x.question === r.question,
              );
              return other && r.outcome !== other.outcome ? (
                <details key={r.run}>
                  <summary>
                    {r.question} · {r.outcome} → {other.outcome}
                  </summary>
                  <p>
                    {r.answer} → {other.answer}{" "}
                    {reason(other) && " · " + reason(other)}
                  </p>
                  {r.expected && <p>Expected · {r.expected}</p>}
                  {[r, other].map((item) => (
                    <div key={item.run}>
                      <strong>{item.mode}</strong>
                      {item.refs.map((k: string) => (
                        <button
                          className="cite"
                          key={k}
                          onClick={() => preview(item.evidence[k])}
                        >
                          {item.evidence[k].name} · p. {item.evidence[k].page}{" "}
                          {item.evidence[k].clause &&
                            " · § " + item.evidence[k].clause}
                        </button>
                      ))}
                      {!item.refs.length && (
                        <small>
                          No validated citation. Open the saved prediction to
                          inspect retrieved passages.
                        </small>
                      )}
                    </div>
                  ))}
                </details>
              ) : null;
            })}
        </details>
      ))}
      {report?.audit && (
        <details>
          <summary>Integrity and semantic coverage</summary>
          <p>
            Full-corpus exclusion · {report.audit.allowListExclusion}. This is
            an identity check. A dispute flags both sides and cannot establish
            which source is false. Select a configuration to see its actual
            comparison coverage.
          </p>
          {modes.map(
            (m) =>
              report.audit[m] && (
                <p key={m}>
                  {m} · {report.audit[m].tested} distinct passages compared ·{" "}
                  {report.audit[m].disputedTest} of compared test passages
                  disputed · {report.audit[m].legitimateDisputed} of compared
                  references disputed.
                </p>
              ),
          )}
        </details>
      )}
      <div className="line exports">
        {["json", "csv", "md"].map((f) => (
          <button
            className="plain"
            key={f}
            disabled={!exportData}
            onClick={() =>
              saveFile(
                "verity-evaluation." + f,
                f === "json"
                  ? JSON.stringify(exportData, null, 2)
                  : f === "csv"
                    ? table.map((r) => r.map(escape).join(",")).join("\n")
                    : table
                        .map(
                          (r, i) =>
                            "| " +
                            r.join(" | ") +
                            " |" +
                            (i === 0 ? "\n|" + "---|".repeat(r.length) : ""),
                        )
                        .join("\n"),
              )
            }
          >
            Export {f.toUpperCase()}
          </button>
        ))}
      </div>
    </>
  );
}
