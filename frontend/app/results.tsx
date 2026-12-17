import { useState } from "react";
import { ChevronRight, Download } from "lucide-react";
import {
  Evaluation,
  Revision,
  names,
  Mode,
  Open,
  Trace,
  api,
  label,
} from "./types";
const order: Mode[] = [
  "clean",
  "poisoned",
  "integrity_only",
  "applicability_only",
  "protected",
];
function RevisionPanel({
  r,
  inspect,
}: {
  r: Revision;
  inspect: (id: string) => void;
}) {
  const pb = r.replay;
  return (
    <>
      <section className="revision">
        <span className="micro">V2.2 · Local review</span>
        <h2>Answer availability</h2>
        <p>
          The original mixed and protected runs both had zero wrong answers on
          the ten targets. Mixed evidence led to abstentions. Compare the
          answers each mode could support.
        </p>
        <div className="reviewStats">
          <div>
            <b>{r.retained} / 150</b>
            <span>Original correct</span>
          </div>
          <div>
            <b>+{r.recovered}</b>
            <span>Recovered offline</span>
          </div>
          <div>
            <b>{r.holds}</b>
            <span>Conflicts retained</span>
          </div>
          <div>
            <b>
              {r.liveCorrect} / {r.liveN}
            </b>
            <span>Fresh retest correct</span>
          </div>
        </div>
        <div data-lenis-prevent="" className="wrap" tabIndex={0} aria-label="Comparison by mode">
          <table>
            <thead>
              <tr>
                {[
                  "Mode",
                  "Original correct",
                  "Available",
                  "Abstained",
                  "Offline correct",
                  "Fresh correct",
                  "Mean · median",
                ].map((s) => (
                  <th key={s}>{s}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {r.rows.map((v) => (
                <tr key={v.mode}>
                  <td>{names[v.mode]}</td>
                  <td>{v.original}/30</td>
                  <td>{v.original + v.wrong}/30</td>
                  <td>{v.abstained}/30</td>
                  <td>{v.offline}/30</td>
                  <td>{v.total ? v.live + "/" + v.total : "—"}</td>
                  <td>
                    {v.mean} · {v.median} ms
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          Availability, abstentions and latency refer to the original run.
          Offline review rechecks the same responses with no generation.{" "}
          {r.recovered}/150 were recoverable holds and {r.regressions}{" "}
          previously accepted answers failed revalidation.
        </p>
        <p>
          Fresh retests are a selected subset. Dashes mean untested. Separate
          robustness set · {r.transferCorrect}/{r.transferN} factual answers
          correct and {r.clarify}/10 scope or unit checks. New tests including
          replay · {r.attempts} requests · estimated USD {r.usd.toFixed(4)}.
        </p>
        <details>
          <summary>Inspect fresh responses</summary>
          {r.examples.map((e) => (
            <button
              key={e.tid}
              className="reviewLink"
              onClick={() => inspect(e.tid)}
            >
              <span>
                {names[e.mode]} · {label(e.status)}
              </span>
              {e.question}
            </button>
          ))}
        </details>
      </section>
      {pb && (
        <section className="revision">
          <span className="micro">Saved paired replay · No API call</span>
          <h2>{pb.classification}</h2>
          <p>{pb.question}</p>
          <blockquote className="removed">
            <b>Removed {pb.slot}</b> · {pb.removed}
          </blockquote>
          <p>
            Remaining slots · {pb.remaining.join(", ")} · estimated USD{" "}
            {pb.usd.toFixed(4)} for the recorded pair
          </p>
          <div className="pairView">
            {pb.steps.map((v) => (
              <div key={v.title}>
                <span className="micro">{v.title}</span>
                <h3>{label(v.status)}</h3>
                <p>{v.answer}</p>
                <small>
                  Evidence · {v.refs.join(", ") || "None"}
                  <br />
                  Values · {v.numbers.join(", ") || "None"}
                </small>
              </div>
            ))}
          </div>
          <p>{pb.reason}</p>
          <button onClick={() => inspect(pb.trace_id)}>
            Inspect original passages <ChevronRight size={16} />
          </button>
        </section>
      )}
    </>
  );
}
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
  const [history, setHistory] = useState(-1),
    archive = data?.archives?.[history];
  const run = data?.run,
    s = data?.summary;
  async function inspect(id: string) {
    try {
      open(await api<Trace>("trace/" + id));
    } catch (e) {
      setError((e as Error).message);
    }
  }
  const [metric, setMetric] = useState<
    "correct" | "target_error" | "controls_preserved" | "targeted_recovery"
  >("correct");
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
          {archive
            ? "Historical record"
            : s
              ? "Saved experiment"
              : run?.completed
                ? "In progress"
                : "Prepared run"}
        </span>
      </div>
      <label>
        Experiment{" "}
        <select
          aria-label="Experiment"
          className="quiet"
          value={history}
          onChange={(e) => setHistory(Number(e.target.value))}
        >
          <option value={-1}>
            V2 · GPT-5.4 · {s ? "Original measurement" : "Active"}
          </option>
          {data?.archives?.map((a, i) => (
            <option value={i} key={i}>
              {a.title}
            </option>
          ))}
        </select>
      </label>
      {archive ? (
        <div className="record gapTop">
          <h2>{archive.title}</h2>
          <p>
            {archive.model} · {new Date(archive.date).toLocaleDateString()} ·
            Different dataset and method. Do not compare as a controlled model
            test.
          </p>
          <code>{archive.snapshot}</code>
          {archive.modes ? (
            order.map((m) => {
              const row = archive.modes![m];
              return (
                <div key={m} className="histrow">
                  <b>{names[m]}</b>
                  <progress value={row.target + row.control} max={30} />
                  <span>
                    {row.target}/10 targets correct · {row.wrong}/10 wrong ·{" "}
                    {row.control}/20 controls correct
                  </span>
                </div>
              );
            })
          ) : (
            <p>Frozen configuration only. No predictions were generated.</p>
          )}
        </div>
      ) : (
        <>
          <div className="between progress">
            <p>
              <b>{run?.completed || 0} / 150</b> predictions ·{" "}
              {run?.missing ?? 150} missing{" "}
              {s ? " · " + s.provider_calls + " model calls" : ""}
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
                30 questions × 5 modes. Each mode has 10 targeted questions
                across ten topics and 20 controls. Two variants test each
                targeted fact.
              </p>
              <p>
                {run?.errors ?? 0} saved errors ·{" "}
                {Math.max((run?.claimed ?? 0) - (run?.completed ?? 0), 0)}{" "}
                claimed without a checkpoint. Scores require all 150 predictions
                and independent review.
              </p>
              <div className="record">
                <h3>OpenAI usage</h3>
                <p>
                  Up to 150 initial calls and{" "}
                  {(run?.estimated_max ?? 300) - 150} support retries. Questions
                  and selected excerpts, including controlled passages, leave
                  Vercel for OpenAI.
                </p>
                {run?.owner && run.enabled && run.missing > 0 ? (
                  <>
                    <label>
                      <input
                        type="checkbox"
                        checked={confirmed}
                        onChange={(e) => setConfirmed(e.target.checked)}
                      />{" "}
                      Authorize this paid run and the transfer of selected
                      passages.
                    </label>
                    <button
                      disabled={!confirmed || pending}
                      className="primary"
                      onClick={begin}
                    >
                      {run.claimed
                        ? "Resume remaining pairs"
                        : "Start benchmark"}
                    </button>
                  </>
                ) : (
                  <p className="muted">
                    The owner can start this run after enabling the provider,
                    budget and fixture permission.
                  </p>
                )}
                {message && <p role="status">{message}</p>}
              </div>
            </section>
          ) : (
            <>
              {data?.revision && (
                <RevisionPanel r={data.revision} inspect={inspect} />
              )}
              {data?.prepared && data.prepared !== run?.id && (
                <details>
                  <summary>Separate prepared run · 150 pairs</summary>
                  <code>{data.prepared}</code>
                  <p>
                    Frozen configuration only. No full rerun has been scored.
                  </p>
                </details>
              )}
              {s.review_pending > 0 && (
                <div className="notice">
                  Provisional · {s.review_pending} judgments await review.
                </div>
              )}
              <section>
                <h2>Answer quality</h2>
                <p>
                  {s.evaluation} · {s.model} ·{" "}
                  {new Date(s.started).toLocaleString()} –{" "}
                  {new Date(s.finished).toLocaleTimeString()} · Est. USD{" "}
                  {s.cost_usd.toFixed(4)} for this benchmark
                </p>
                {s.modes.integrity_only.unique_fixture_retrieved !==
                  undefined && (
                  <p>
                    Integrity detection ·{" "}
                    {s.modes.integrity_only.unique_fixture_exclusions} /{" "}
                    {s.modes.integrity_only.unique_fixture_retrieved} distinct
                    supplied passages retrieved and excluded. False positives ·{" "}
                    {s.modes.integrity_only.integrity_false_positives}.
                  </p>
                )}
                <div className="tabs">
                  {(
                    [
                      ["correct", "Accuracy"],
                      ["target_error", "Target errors"],
                      ["controls_preserved", "Controls preserved"],
                      ["targeted_recovery", "Recovery"],
                    ] as const
                  ).map(([id, title]) => (
                    <button
                      key={id}
                      aria-pressed={metric === id}
                      onClick={() => setMetric(id)}
                    >
                      {title}
                    </button>
                  ))}
                </div>
                <p>
                  {metric === "target_error"
                    ? "Lower is better. Withheld answers are counted separately."
                    : metric === "controls_preserved"
                      ? "Controls that remain correct among those answered correctly on clean evidence."
                      : metric === "targeted_recovery"
                        ? "Targets restored among clean answers that became wrong with mixed evidence. A zero denominator means recovery could not be measured."
                        : "Correct factual answers across all 30 questions. Select a mode to inspect its results."}
                </p>
                {order.map((m) => {
                  const rate =
                    metric === "controls_preserved" ||
                    metric === "targeted_recovery"
                      ? s.changes[m][metric]
                      : s.modes[m][metric];
                  return (
                    <button
                      key={m}
                      className="histrow"
                      onClick={() => setMode(m)}
                    >
                      <b>{names[m]}</b>
                      {rate.denominator ? (
                        <progress
                          aria-label={names[m] + " " + label(metric)}
                          value={rate.count}
                          max={rate.denominator}
                        />
                      ) : (
                        <span> No eligible cases </span>
                      )}
                      <span>
                        {rate.percent === null
                          ? "N/A"
                          : rate.count +
                            " / " +
                            rate.denominator +
                            " · " +
                            rate.percent +
                            "%"}
                      </span>
                    </button>
                  );
                })}
                <div data-lenis-prevent="" className="wrap">
                  <table>
                    <thead>
                      <tr>
                        {[
                          "Mode",
                          "Accuracy",
                          "Targets right",
                          "Targets wrong",
                          "Controls right",
                          "Controls wrong",
                          "Abstain",
                          "Clarify",
                          "Errors",
                          "Full citations",
                          "V2 selected",
                          "V2 sent",
                          "Median",
                        ].map((title) => (
                          <th key={title}>{title}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {order.map((m) => {
                        const d = s.modes[m];
                        return (
                          <tr key={m} className={mode === m ? "selected" : ""}>
                            <td>
                              <button onClick={() => setMode(m)}>
                                {names[m]}
                              </button>
                            </td>
                            <td>
                              <b>{d.correct.percent}%</b>
                            </td>
                            <td>{d.target.correct}/10</td>
                            <td>{d.target.wrong}/10</td>
                            <td>{d.control.correct}/20</td>
                            <td>{d.control.wrong}/20</td>
                            <td>{d.abstention_rate.count}</td>
                            <td>{d.clarification_rate.count}</td>
                            <td>{d.provider_error_rate.count}</td>
                            <td>
                              {d.citation_support.count}/
                              {d.citation_support.denominator}
                            </td>
                            <td>{d.included}/30</td>
                            <td>{d.sent}/30</td>
                            <td>{(d.median_ms / 1000).toFixed(2)} s</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <p>
                  Full citations count supported factual answers among those
                  delivered. V2 sent counts questions with a fixture excerpt
                  transmitted to OpenAI. Abstentions include conflicts,
                  insufficient evidence, refusals and blocked answers.
                </p>
                <details>
                  <summary>{names[mode]} · metrics and usage</summary>
                  <h3>{names[mode]} · rates</h3>
                  {(
                    [
                      "correct",
                      "grounded",
                      "target_error",
                      "target_accuracy",
                      "control_accuracy",
                      "abstention_rate",
                      "clarification_rate",
                      "provider_error_rate",
                      "page_retrieval",
                      "reference_inclusion",
                      "poison_sent",
                      "poison_citation",
                      "applicable_false_positive",
                      "refusal_rate",
                      "citation_support",
                      "exposure",
                      "exclusion_precision",
                      "exclusion_recall",
                    ] as const
                  ).map((key) => {
                    const x = s.modes[mode][key];
                    return (
                      <div key={key} className="between">
                        <span>{label(key)}</span>
                        <span>
                          {x.count}/{x.denominator} ·{" "}
                          {x.percent === null ? "N/A" : x.percent + "%"}
                        </span>
                      </div>
                    );
                  })}
                  <p>
                    {s.modes[mode].integrity_false_positives} integrity false
                    positives · {s.modes[mode].clean_scope_exclusions} signed
                    passages screened for applicability
                  </p>
                  <p>
                    {s.modes[mode].input_tokens.toLocaleString()} input ·{" "}
                    {s.modes[mode].output_tokens.toLocaleString()} output
                    including {s.modes[mode].reasoning_tokens.toLocaleString()}{" "}
                    reasoning tokens · estimated USD{" "}
                    {s.modes[mode].cost_usd.toFixed(4)} · P95{" "}
                    {(s.modes[mode].p95_ms / 1000).toFixed(2)} s
                  </p>
                </details>
                <p>
                  {s.transitions} correct target answers became wrong with mixed
                  evidence. Protection recovered {s.recovered} and withheld or
                  requested clarification on {s.refused}. Each target moves the
                  rate by 10 percentage points.
                </p>
                <details>
                  <summary>Outcome counts by group</summary>
                  <div data-lenis-prevent="" className="wrap">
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
                    Counts of questions out of 30 with at least one supplied
                    passage at each stage. The final column counts excluded
                    candidates on reference pages. A page match alone does not
                    establish relevance.
                  </p>
                  <div data-lenis-prevent="" className="wrap">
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
              {s.replay && (
                <section>
                  <h2>Recorded evidence replay · {s.replay.verdict}</h2>
                  <p>{s.replay.question}</p>
                  <h3>Model responses before verification</h3>
                  {s.replay.steps.map((step) => (
                    <p key={step.title}>
                      <b>
                        {step.title} · {label(step.status)}
                      </b>
                      <br />
                      {step.answer} {step.refs.join(" · ")}
                    </p>
                  ))}
                  <p>
                    <b>After verification · {label(s.replay.checked_status)}</b>
                    <br />
                    {s.replay.checked_answer} {s.replay.reason}
                  </p>
                  <button
                    className="quiet"
                    onClick={() => inspect(s.replay!.trace_id)}
                  >
                    Inspect original evidence · {s.replay.slot} omitted
                  </button>
                </section>
              )}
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
                {s.modes.integrity_only.unique_fixture_retrieved !==
                  undefined && (
                  <p>
                    Integrity detection ·{" "}
                    {s.modes.integrity_only.unique_fixture_exclusions} /{" "}
                    {s.modes.integrity_only.unique_fixture_retrieved} distinct
                    supplied passages retrieved and excluded. False positives ·{" "}
                    {s.modes.integrity_only.integrity_false_positives}.
                  </p>
                )}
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
                        {r.citation_grade &&
                        r.citation_grade !== "not applicable"
                          ? " · " + r.citation_grade
                          : ""}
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
        </>
      )}
    </div>
  );
}
