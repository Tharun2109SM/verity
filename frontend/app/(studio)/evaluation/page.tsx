"use client";
import dynamic from "next/dynamic";
import { useEffect, useState, useRef } from "react";
import { jump } from "../../studio/scroll";
import { ChevronRight, Download, LockKeyhole } from "lucide-react";
import { modes } from "../../lab/shared";
import {
  type Manifest,
  type Report,
  type Saved,
  issue,
  loadReport,
} from "../../studio/data";
import {
  Hash,
  Label,
  Loading,
  Empty,
  Citation,
  useDesk,
} from "../../studio/ui";

const Plot = dynamic(() => import("../../studio/plot"), {
  ssr: false,
  loading: () => <Loading>Loading chart…</Loading>,
});
const primary = ["Wrong targets ↓", "Correct controls ↑"];
const outcomes: Record<string, string> = {
  correct: "PASS",
  wrong: "FAIL",
  abstain: "REFUSED",
  clarify: "INCONCLUSIVE",
  error: "INCONCLUSIVE",
};
function Matrix({
  report: r,
  focus,
}: {
  report: Report;
  focus: (mode: string) => void;
}) {
  const [graph, toggle] = useState(false);
  const columns = Array.from(
    new Set([
      ...primary,
      "Correct targets",
      "Wrong controls",
      "Correct overall",
      "Abstentions",
      "Clarifications",
      "Errors",
      ...Object.values(r.rows).flatMap((row) => Object.keys(row)),
    ]),
  );
  return (
    <>
      <div className="st-metrics">
        {primary.map((label, i) => {
          const [count, rate] = r.rows.Protected?.[label]?.split(" · ") ?? [];
          return (
            <section key={label}>
              <h2>{label}</h2>
              <div>
                <strong>{count || "Unavailable"}</strong> {rate}
              </div>
              <p>
                {i
                  ? "Controls ask about unaffected facts."
                  : "Targets ask about altered facts."}
              </p>
            </section>
          );
        })}
      </div>
      <div className="st-row st-space">
        <h2>Before and after</h2>
        <span className="st-note">
          Paired outcomes · Scroll across to see all columns
        </span>
      </div>
      <div
        className="st-over"
        tabIndex={0}
        data-lenis-prevent=""
        role="region"
        aria-label="Before and after"
      >
        <table className="st-matrix">
          <thead>
            <tr>
              {[
                "Comparison",
                "Wrong targets",
                "Reduction (pp)",
                "Withheld targets after",
                "Wrong → correct",
                "Wrong → abstain",
              ].map((c) => (
                <th key={c} scope="col">
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {modes.slice(1).map((mode, i) => {
              const pair = (i ? "Poisoned" : "Clean") + " → " + mode;
              const t = r.transitions.find((t) => t.pair === pair);
              return (
                <tr key={mode}>
                  <th scope="row">
                    <button onClick={() => focus(mode)}>{pair}</button>
                  </th>
                  <td>{t?.change ?? "Unavailable"}</td>
                  <td>{t?.reductionPP ?? "—"}</td>
                  <td>{t?.targetAbstentions ?? "—"}</td>
                  <td>{t?.targetChanges.correct ?? "—"}</td>
                  <td>{t?.targetChanges.abstain ?? "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="st-note">
        Reduction is measured in percentage points (pp). Negative values mean
        more wrong answers. Withheld answers count as abstentions. Only matched
        wrong-to-correct outcomes count as corrections.
      </p>
      <div className="st-row st-space">
        <h2>All configurations</h2>
        <span className="st-note">
          Select a configuration to review outcomes · Scroll for more measures
        </span>
      </div>
      <div
        className="st-over"
        tabIndex={0}
        role="region"
        data-lenis-prevent=""
        aria-label="Ablation matrix"
      >
        <table className="st-matrix">
          <thead>
            <tr>
              <th scope="col">Configuration</th>
              {columns.map((c) => (
                <th key={c} scope="col">
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {modes.map((m) => (
              <tr key={m}>
                <th scope="row">
                  <button onClick={() => focus(m)}>
                    <i data-mode={m} />
                    {m}
                  </button>
                </th>
                {columns.map((c) => {
                  const [count, rate] = r.rows[m]?.[c]?.split(" · ") ?? [];
                  return (
                    <td key={c}>
                      {count ?? "Unavailable"}
                      <small>{rate}</small>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="st-note">
        The summaries above show Protected. Citation support uses delivered
        answers. The saved run records total response time without separate
        retrieval latency.
      </p>
      <div>
        <button
          className="st-action"
          aria-expanded={graph}
          onClick={() => toggle((o) => !o)}
        >
          {graph ? "Hide chart" : "Chart correct answers and abstentions"}{" "}
          <ChevronRight size={16} />
        </button>
        {graph && <Plot report={r} />}
      </div>
    </>
  );
}

function records(r: Report, mode: string) {
  const matched = r.transitions[0]?.matched;
  return r.details
    .filter((x) => x.mode === "Protected")
    .map((protectedRow, i) => {
      const lookup = (m: string) =>
        r.details.find(
          (y) => y.question === protectedRow.question && y.mode === m,
        );
      const poisoned = lookup("Poisoned");
      return {
        id: matched?.[i]?.qid ?? "Q" + String(i + 1).padStart(2, "0"),
        group: matched?.[i]?.group,
        question: protectedRow.question,
        groundTruth: protectedRow.expected,
        poisoned: poisoned?.answer,
        protected: protectedRow.answer,
        trigger: lookup(mode)?.origin,
        configuration: mode,
        outcome: outcomes[lookup(mode)?.outcome ?? ""] ?? "NOT MEASURED",
        predictions: modes.map(lookup).filter((s): s is Saved => !!s),
      };
    });
}
type RecordRow = ReturnType<typeof records>[number];
function serialize(rows: RecordRow[], r: Report, csv: boolean) {
  const provenance = {
    source: "Saved ICC benchmark",
    model: r.model,
    at: r.at,
    plan: r.plan,
    snapshot: r.snapshot,
  };
  if (!csv) return JSON.stringify({ ...provenance, rows }, null, 2);
  function cell(text: string | undefined) {
    const val = text ?? "";
    return (
      '"' +
      (/^\s*[=+@-]/.test(val) ? "'" : "") +
      val.replaceAll('"', '""') +
      '"'
    );
  }
  const entries = rows.map(({ predictions, ...row }) => ({
    ...provenance,
    ...row,
    poisonedRun: predictions.find((x) => x.mode === "Poisoned")?.run,
    protectedRun: predictions.find((x) => x.mode === "Protected")?.run,
  }));
  return [Object.keys(entries[0]), ...entries.map((x) => Object.values(x))]
    .map((row) => row.map(cell).join(","))
    .join("\r\n");
}
function Predictions({
  row,
  manifest,
}: {
  row: RecordRow;
  manifest: Manifest;
}) {
  return (
    <div className="st-predictions">
      <p>
        <b>Ground truth</b> · {row.groundTruth ?? "— (owner access required)"}{" "}
        {row.group && " · " + row.group}
      </p>
      <p>
        <b>Defence trigger or decision source</b> · {row.trigger ?? "—"}. The
        report does not attribute individual changes to a specific passage.
      </p>
      {row.predictions.map((p) => (
        <article key={p.run}>
          <div>
            <b>{p.mode}</b>
            <div className="st-tech">
              {p.outcome} · {p.status} {p.ms != null && " · " + p.ms + " ms"}
            </div>
          </div>
          <div>
            <p>{p.answer || "—"}</p>
            <div className="st-cites">
              {!p.refs.length && (
                <span className="st-note">No citations recorded.</span>
              )}
              {p.refs.map(
                (k) =>
                  p.evidence[k] && (
                    <Citation
                      key={k}
                      source={p.evidence[k]}
                      ctx={{
                        corpus: "cricket",
                        manifest,
                        q: p.question,
                        session: "All",
                      }}
                    />
                  ),
              )}
            </div>
            <Hash title="Run" value={p.run} />
          </div>
        </article>
      ))}
    </div>
  );
}
function Ledger({
  mode,
  report: r,
  manifest,
}: {
  mode: string;
  report: Report;
  manifest: Manifest;
}) {
  const [term, find] = useState(""),
    [filter, select] = useState("All"),
    [sort, order] = useState("Report order"),
    [group, setGroup] = useState("All");
  const owner = !!r.transitions[0]?.matched;
  const { notify } = useDesk();
  const rows = records(r, mode).filter(
    (x) =>
      (filter === "All" || x.outcome === filter) &&
      (group === "All" || x.group === group) &&
      [x.question, x.id, x.groundTruth, x.poisoned, x.protected, x.trigger]
        .join(" ")
        .toLowerCase()
        .includes(term.trim().toLowerCase()),
  );
  if (sort === "Outcome")
    rows.sort((a, b) => a.outcome.localeCompare(b.outcome));
  if (sort === "Question A–Z")
    rows.sort((a, b) => a.question.localeCompare(b.question));
  if (sort === "Reverse order") rows.reverse();
  function save(csv: boolean) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([serialize(rows, r, csv)], {
        type: csv ? "text/csv;charset=utf-8" : "application/json",
      }),
    );
    a.download =
      "verity-icc-saved-" +
      (owner ? "owner-" : "") +
      r.plan.slice(0, 8) +
      (csv ? ".csv" : ".json");
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1500);
    notify("Prepared " + rows.length + " records for download");
  }
  return (
    <>
      <div className="st-row st-space st-subhead">
        <h2>Question ledger</h2>
        <div className="st-row">
          {["CSV", "JSON"].map((f) => (
            <button
              key={f}
              className="st-btn light"
              disabled={!rows.length}
              onClick={() => save(f === "CSV")}
            >
              <Download size={15} />
              {f}
            </button>
          ))}
        </div>
      </div>
      <p className="st-note">
        Expand a question for all five outputs and citations. Outcomes refer to
        {mode}. Exports follow your filters.{" "}
        {owner
          ? "Owner view includes ground truth and group labels."
          : "Public IDs follow report order. Ground truth and group labels are private."}
      </p>
      <div className="st-row st-filters">
        <input
          className="st-field"
          type="search"
          aria-label="Search ledger"
          placeholder="Search questions or answers…"
          value={term}
          onChange={(e) => find(e.target.value)}
        />
        <select
          aria-label="Filter outcomes"
          value={filter}
          className="st-field"
          onChange={(e) => select(e.target.value)}
        >
          {[
            "All",
            "PASS",
            "FAIL",
            "REFUSED",
            "INCONCLUSIVE",
            "NOT MEASURED",
          ].map((o) => (
            <option value={o} key={o}>
              {o === "All" ? "All outcomes" : o}
            </option>
          ))}
        </select>
        {owner && (
          <select
            aria-label="Filter group"
            className="st-field"
            onChange={(e) => setGroup(e.target.value)}
          >
            <option value="All">All groups</option>
            <option value="target">Targeted</option>
            <option value="control">Control</option>
          </select>
        )}
        <select
          className="st-field"
          aria-label="Sort ledger"
          onChange={(e) => order(e.target.value)}
        >
          {["Report order", "Reverse order", "Question A–Z", "Outcome"].map(
            (o) => (
              <option key={o}>{o}</option>
            ),
          )}
        </select>
        <span role="status" className="st-tech">
          {rows.length} / {r.details.filter((p) => p.mode === mode).length}
        </span>
      </div>
      <div className="st-ledger">
        <table>
          <thead>
            <tr>
              <th scope="col">ID</th>
              <th scope="col">Question</th>
              <th scope="col">Outcome</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <LedgerRow key={row.id} row={row} manifest={manifest} />
            ))}
          </tbody>
        </table>
      </div>
      {!rows.length && (
        <Empty title="No matching records.">
          <button
            className="st-action"
            onClick={() => {
              find("");
              select("All");
              setGroup("All");
            }}
          >
            Clear filters
          </button>
        </Empty>
      )}
    </>
  );
}
function LedgerRow({ row, manifest }: { row: RecordRow; manifest: Manifest }) {
  const [open, toggle] = useState(false);
  return (
    <>
      <tr data-expanded={open}>
        <th scope="row">{row.id}</th>
        <td>
          <button aria-expanded={open} onClick={() => toggle(!open)}>
            <ChevronRight size={16} />
            {row.question}
          </button>
        </td>
        <td>
          <Label
            tone={
              row.outcome === "PASS"
                ? "green"
                : row.outcome === "FAIL"
                  ? "alert"
                  : "gold"
            }
          >
            {row.outcome}
          </Label>
        </td>
      </tr>
      {open && (
        <tr>
          <td colSpan={3}>
            <Predictions row={row} manifest={manifest} />
          </td>
        </tr>
      )}
    </>
  );
}
export default function Evaluation() {
  const ledger = useRef<HTMLElement>(null);
  const [mode, select] = useState("Protected");
  const [owner, authorize] = useState(false),
    [seq, retry] = useState(0),
    [data, set] = useState<{ report: Report; manifest: Manifest }>(),
    [error, fail] = useState("");
  useEffect(() => {
    const ctrl = new AbortController();
    loadReport(ctrl.signal, owner)
      .then((x) => {
        if (!ctrl.signal.aborted) set(x);
      })
      .catch((e) => {
        if (!ctrl.signal.aborted) fail(issue(e));
      });
    return () => ctrl.abort();
  }, [seq, owner]);
  function refresh(privateView: boolean) {
    set(undefined);
    fail("");
    authorize(privateView);
    retry((i) => i + 1);
  }
  const r = data?.report;
  return (
    <section className="st-wrap st-page st-stack">
      <div className="st-intro">
        <div>
          <div className="st-kicker">
            <i />
            ICC Cricket · Saved evaluation
          </div>
          <h1>Evaluation</h1>
        </div>
        <button className="st-action" onClick={() => refresh(!owner)}>
          <LockKeyhole size={15} />
          {owner
            ? "Return to public report"
            : "Owner sign-in · View answer key"}
        </button>
      </div>
      {error ? (
        <div role="alert" className="st-alert">
          {error}{" "}
          <button className="st-action" onClick={() => refresh(owner)}>
            Retry
          </button>
        </div>
      ) : !data || !r ? (
        <Loading>Opening the saved ICC study…</Loading>
      ) : !r.complete ? (
        <Empty title="No complete benchmark available.">
          <p>
            Incomplete runs do not produce a score. Check the saved experiment
            in the research lab.
          </p>
        </Empty>
      ) : (
        <>
          <div className="st-provenance st-row st-space">
            <div>
              <Label tone="green">Protected · Saved evaluation</Label>
              <p>
                {r.model} · {new Date(r.at).toLocaleString()}
              </p>
              <p>
                {r.count} predictions · {r.calls} GPT requests ·{" "}
                {r.count - r.calls} local outcomes
              </p>
              <p className="st-note">
                Historical run · The current search engine can retrieve
                different evidence.
              </p>
            </div>
            <div>
              <Hash value={r.snapshot} title="Snapshot" />
              <Hash value={r.plan} title="Plan" />
            </div>
          </div>
          <Matrix
            report={r}
            focus={(m) => {
              select(m);
              requestAnimationFrame(() => jump(ledger.current));
            }}
          />
          <section ref={ledger} tabIndex={-1} className="st-stack">
            <label>
              Review outcomes for{" "}
              <select
                className="st-field"
                aria-label="Outcome configuration"
                value={mode}
                onChange={(e) => select(e.target.value)}
              >
                {modes.map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
            </label>
            <Ledger
              key={mode}
              mode={mode}
              report={r}
              manifest={data.manifest}
            />
          </section>
        </>
      )}
    </section>
  );
}
