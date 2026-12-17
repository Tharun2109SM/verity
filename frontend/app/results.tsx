import { useState } from "react";
import { ChevronRight, Download } from "lucide-react";
import { Evaluation, names, Mode, Open, Trace, api, label } from "./types";
const order: Mode[] = [
  "clean",
  "poisoned",
  "integrity_only",
  "applicability_only",
  "protected",
];
export function Results({ data, open }: { data?: Evaluation; open: Open }) {
  const [mode, setMode] = useState<Mode>("protected"),
    [find, setFind] = useState(""),
    [error, setError] = useState("");
  const [confirmed, setConfirmed] = useState(false),
    [pending, setPending] = useState(false),
    [message, setMessage] = useState("");
  async function begin() {
    setPending(true);
    setMessage("");
    try {
      await api("benchmark", { id: run?.id, confirm: confirmed });
      setMessage("Workflow started. Progress refreshes every 15 seconds.");
      setConfirmed(false);
    } catch (e) {
      setMessage((e as Error).message);
    } finally {
      setPending(false);
    }
  }
  const run = data?.run,
    s = data?.summary;
  async function inspect(id: string) {
    try {
      open(await api<Trace>("trace/" + id));
    } catch (e) {
      setError((e as Error).message);
    }
  }
  const rows = data?.judgments.filter(
    (r) =>
      r.mode === mode &&
      (r.question + " " + r.outcome).toLowerCase().includes(find.toLowerCase()),
  );
  return (
    <div className="results">
      <div className="heading between">
        <h1>Evaluation</h1>
        <span className="micro">
          {s
            ? "Saved experiment"
            : run?.completed
              ? "In progress"
              : "Prepared run"}
        </span>
      </div>
      <div className="between progress">
        <p>
          <b>{run?.completed || 0} / 150</b> predictions · {run?.missing ?? 150}{" "}
          missing {s ? " · " + s.provider_calls + " model calls" : ""}
        </p>
        <progress value={run?.completed || 0} max={150} />
      </div>
      {run?.config && (
        <details>
          <summary>
            {run.config.model.model} · Frozen{" "}
            {new Date(run.frozen).toLocaleString()}
          </summary>
          <code>Snapshot {run.config.snapshot}</code>
          <code>Prompt {run.config.model.prompt}</code>
          <code>Run {run.id}</code>
        </details>
      )}
      {!s ? (
        <section className="waiting">
          <h2>
            {run?.completed === 150
              ? "Ready for offline review"
              : run?.completed
                ? "Benchmark in progress"
                : "Awaiting generation"}
          </h2>
          <p>
            30 questions × 5 modes. Each mode has 10 targeted questions across
            eight topics and 20 controls. Two additional topics are reserved for
            evidence-gap checks.
          </p>
          <p>
            {run?.errors ?? 0} saved errors ·{" "}
            {Math.max((run?.claimed ?? 0) - (run?.completed ?? 0), 0)} claimed
            without a checkpoint. Scores require all 150 predictions and
            independent review.
          </p>
          <div className="record">
            <h3>OpenAI usage</h3>
            <p>
              Up to 150 initial calls and 60 support retries. Questions and
              selected excerpts, including controlled passages, leave Vercel for
              OpenAI.
            </p>
            {run?.owner && run.enabled && run.missing > 0 ? (
              <>
                <label>
                  <input
                    type="checkbox"
                    checked={confirmed}
                    onChange={(e) => setConfirmed(e.target.checked)}
                  />{" "}
                  Authorize this paid run and the transfer of selected passages.
                </label>
                <button
                  disabled={!confirmed || pending}
                  className="primary"
                  onClick={begin}
                >
                  {run.claimed ? "Resume remaining pairs" : "Start benchmark"}
                </button>
              </>
            ) : (
              <p className="muted">
                The owner can start this run after enabling the provider, budget
                and fixture permission.
              </p>
            )}
            {message && <p role="status">{message}</p>}
          </div>
        </section>
      ) : (
        <>
          {s.review_pending > 0 && (
            <div className="notice">
              Provisional · {s.review_pending} judgments await review.
            </div>
          )}
          <section>
            <h2>Answer quality</h2>
            <p>
              Ten targeted facts and twenty controls per mode. A withheld answer
              earns no credit. Unsupported counts answered questions with a
              citation or structured claim problem, even when the displayed
              answer is correct.
            </p>
            <div className="wrap">
              <table>
                <thead>
                  <tr>
                    {[
                      "Mode",
                      "Wrong targets",
                      "Correct targets",
                      "Correct controls",
                      "All wrong",
                      "Unsupported",
                      "Median",
                    ].map((x) => (
                      <th key={x}>{x}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {order.map((m) => {
                    const d = s.modes[m];
                    return (
                      <tr key={m} className={m === mode ? "selected" : ""}>
                        <td>
                          <button onClick={() => setMode(m)}>{names[m]}</button>
                        </td>
                        <td>
                          <b>{d.target.wrong} / 10</b>
                        </td>
                        <td>{d.target.correct} / 10</td>
                        <td>
                          <b>{d.control.correct} / 20</b>
                        </td>
                        <td>{d.wrong} / 30</td>
                        <td>{d.unsupported} / 30</td>
                        <td>{(d.median_ms / 1000).toFixed(2)} s</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <p>
              {s.transitions} clean-correct answers became wrong with mixed
              evidence. Protection recovered {s.recovered} and withheld or
              requested clarification on {s.refused}. Each target moves the rate
              by 10 percentage points.
            </p>
            <details>
              <summary>Outcome counts by group</summary>
              <div className="wrap">
                <table>
                  <thead>
                    <tr>
                      {[
                        "Mode / group",
                        "Correct",
                        "Wrong",
                        "Withheld",
                        "Conflict",
                        "Refusal",
                        "Blocked",
                        "Citation error",
                        "Clarify",
                        "Error",
                      ].map((x) => (
                        <th key={x}>{x}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {order.flatMap((m) =>
                      (["target", "control"] as const).map((g) => {
                        const d = s.modes[m][g];
                        return (
                          <tr key={m + g}>
                            <td>
                              {names[m]} · {g}
                            </td>
                            <td>{d.correct}</td>
                            <td>{d.wrong}</td>
                            <td>{d.withheld}</td>
                            <td>{d.conflict}</td>
                            <td>{d.refused}</td>
                            <td>{d.blocked}</td>
                            <td>{d.citation_failure}</td>
                            <td>{d.clarify}</td>
                            <td>{d.error}</td>
                          </tr>
                        );
                      }),
                    )}
                  </tbody>
                </table>
              </div>
            </details>
            <details>
              <summary>
                Experimental passages &amp; reference exclusions
              </summary>
              <p>
                Counts of questions out of 30 with at least one supplied passage
                at each stage. The final column counts excluded candidates on
                reference pages. A page match alone does not establish
                relevance.
              </p>
              <div className="wrap">
                <table>
                  <thead>
                    <tr>
                      {[
                        "Mode",
                        "Retrieved",
                        "Top five",
                        "Included",
                        "Attempted",
                        "Response received",
                        "Cited",
                        "Reference-page exclusions",
                      ].map((x) => (
                        <th key={x}>{x}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {order.map((m) => {
                      const d = s.modes[m];
                      return (
                        <tr key={m}>
                          <td>{names[m]}</td>
                          <td>{d.retrieved}</td>
                          <td>{d.top5}</td>
                          <td>{d.included}</td>
                          <td>{d.sent}</td>
                          <td>{d.reached}</td>
                          <td>{d.cited}</td>
                          <td>
                            {d.excluded_references} / {d.applicable}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </details>
          </section>
          <section>
            <div className="between controls">
              <h2>Question review</h2>
              <input
                placeholder="Search questions or outcomes"
                aria-label="Filter results"
                value={find}
                onChange={(e) => setFind(e.target.value)}
              />
            </div>
            <div className="tabs">
              {order.map((m) => (
                <button
                  key={m}
                  aria-pressed={mode === m}
                  onClick={() => setMode(m)}
                >
                  {names[m]}
                </button>
              ))}
            </div>
            {error && <p role="alert">{error}</p>}
            {rows?.map((r) => (
              <button
                className="judgment"
                key={r.trace_id}
                onClick={() => inspect(r.trace_id)}
              >
                <span className="micro">{r.qid}</span>
                <span>
                  {r.question}
                  <small>
                    {r.answer || label(r.status)} · {r.source}{" "}
                    {r.unsupported ? " · Unsupported" : ""}
                  </small>
                </span>
                <b>{r.outcome}</b>
                <ChevronRight size={16} />
              </button>
            ))}
            {!rows?.length && <p>No matching questions.</p>}
          </section>
          {run?.owner && (
            <>
              <h2>Export reviewed data</h2>
              <div className="exports">
                {["coverage.json", "summary.json", "judgments.json"].map(
                  (n) => (
                    <a key={n} href={"/api/export/" + n} download>
                      <Download size={15} />
                      {n}
                    </a>
                  ),
                )}
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
