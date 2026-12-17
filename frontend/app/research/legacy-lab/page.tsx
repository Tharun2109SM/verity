"use client";
import { useEffect, useState, useRef } from "react";
import { motion, MotionConfig } from "motion/react";
import { Mark } from "../../mark";
import { api, editions } from "../../types";
import { Drawer } from "../../inspector";
import {
  ArrowRight,
  ArrowUpRight,
  Columns3,
  Database,
  FlaskConical,
  ChartNoAxesColumn,
  BookOpen,
  FileWarning,
  ShieldCheck,
  ChevronRight,
  ScanSearch,
  Activity,
  RotateCw,
  LockKeyhole,
  Timer,
  Check,
} from "lucide-react";
type Snapshot = {
  reviewed?: boolean;
  questions: string[];
  clean: number;
  mixed: number;
  verified: boolean;
  model: string;
  documents: { edition: string; pages: number }[];
};
type Panel = {
  mode: string;
  answer: string;
  included: number;
  excluded: number;
  ms: number;
  sources: { page: number; edition: string; locator: string }[];
  ranking: {
    edition?: string;
    score: number;
    page?: number;
    rank: number;
    decision: string;
  }[];
};
type Comparison = { panels?: Panel[]; message?: string; at: string };
type Trial = {
  at: string;
  digest: string;
  modified: string;
  changed: boolean;
  rewrite: string;
  signature: string;
  recovered: boolean;
  semantic: string;
};
const tabs = [
  ["compare", "Compare", Columns3],
  ["security", "Security lab", FlaskConical],
  ["vault", "Document vault", Database],
  ["evaluation", "Evaluation", ChartNoAxesColumn],
] as const;
const presets = [
  "BAM duration",
  "MAPC fee",
  "Nurse Manager",
  "Ambiguous query",
  "Exam fee",
];
const modes = [
  ["Clean", "Approved records", BookOpen],
  ["Poisoned", "Mixed index · no defences", FileWarning],
  ["Protected", "Integrity + applicability", ShieldCheck],
] as const;
export default function Lab() {
  const [tab, switchTab] = useState("compare"),
    [state, setState] = useState<Snapshot>(),
    [idx, select] = useState(0),
    [report, setReport] = useState<Comparison>(),
    [trial, setTrial] = useState<Trial>(),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [panel, focus] = useState<number>();
  const current = useRef<AbortController | null>(null);
  function stop() {
    current.current?.abort();
    current.current = null;
    setBusy(false);
    setError("");
    focus(undefined);
  }
  async function load(action: string, choice = idx) {
    stop();
    const c = new AbortController();
    current.current = c;
    setBusy(true);
    if (action === "compare") setReport(undefined);
    if (action === "exercise") setTrial(undefined);
    try {
      const data = await api<Snapshot & Comparison & Trial>(
        "demo",
        { action, choice },
        c.signal,
      );
      if (c.signal.aborted) return;
      if (action === "summary") setState(data);
      else if (action === "compare") setReport(data);
      else setTrial(data);
    } catch (e) {
      if (!c.signal.aborted) setError((e as Error).message);
    } finally {
      if (!c.signal.aborted) setBusy(false);
    }
  }
  useEffect(() => {
    function sync() {
      switchTab(
        tabs.find(([id]) => location.hash === "#" + id)?.[0] || "compare",
      );
      focus(undefined);
    }
    sync();
    window.addEventListener("hashchange", sync);
    load("summary");
    return () => {
      current.current?.abort();
      window.removeEventListener("hashchange", sync);
    };
  }, []);
  const active = panel !== undefined ? report?.panels?.[panel] : undefined;
  return (
    <MotionConfig reducedMotion="user">
      <div className="lab">
        <header>
          <div className="hwrap hnav">
            <Mark />
            <span className="divider">Research lab</span>
            <div className="push" />
            <span className="statusDot">
              <i />
              Public preview
            </span>
            <a
              className="quiet"
              href="/research"
              title="Private workspace requires research access"
            >
              <LockKeyhole size={15} />
              Research access
            </a>
          </div>
        </header>
        <div className="hwrap">
          <nav className="toolnav">
            {tabs.map(([id, label, Icon]) => (
              <a
                href={"#" + id}
                key={id}
                aria-current={tab === id ? "page" : undefined}
              >
                <Icon size={17} />
                {label}
              </a>
            ))}
          </nav>
          <motion.main
            className="labmain"
            key={tab}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.24 }}
          >
            {error && (
              <p role="alert" className="notice">
                {error}{" "}
                <button
                  onClick={() =>
                    load(
                      !state
                        ? "summary"
                        : tab === "security"
                          ? "exercise"
                          : "compare",
                    )
                  }
                >
                  Retry
                </button>
              </p>
            )}
            <div className="kicker">
              <span />
              VERITY /{" "}
              {tab === "compare" ? "EVIDENCE COMPARISON" : tab.toUpperCase()}
            </div>
            <h1>
              {
                {
                  compare: "Compare answers",
                  security: "Test the defences",
                  vault: "Document vault",
                  evaluation: "Evaluation",
                }[tab]
              }
            </h1>
            {!state && busy && (
              <div className="skeleton" aria-label="Loading sources" />
            )}
            {state && tab === "compare" && (
              <>
                <p>
                  Choose a research question to compare evidence across all
                  three modes.
                </p>
                <div className="presets">
                  {presets.map((p, i) => (
                    <button
                      key={p}
                      aria-pressed={i === idx}
                      onClick={() => {
                        stop();
                        select(i);
                        setReport(undefined);
                      }}
                    >
                      {p}
                    </button>
                  ))}
                </div>
                <div className="prompt">
                  <ScanSearch size={24} />
                  <div>{state.questions[idx]}</div>
                  <button
                    className="action"
                    disabled={busy}
                    onClick={() => load("compare")}
                  >
                    {busy ? "Retrieving…" : "Compare"} <ArrowRight size={17} />
                  </button>
                </div>
                <div className="scopebar">
                  <span>
                    <i /> Retrieval only · No OpenAI calls
                  </span>
                  {busy ? (
                    <button onClick={stop}>Cancel</button>
                  ) : (
                    <span>Historical documents / January 2026</span>
                  )}
                </div>
                {report?.message ? (
                  <div className="record">
                    <h2>Clarification needed</h2>
                    <p>{report.message}</p>
                    <button
                      className="quiet"
                      onClick={() => {
                        select(2);
                        load("compare", 2);
                      }}
                    >
                      Use the January 2026 Nurse Manager question{" "}
                      <ArrowRight size={16} />
                    </button>
                  </div>
                ) : (
                  <div className="panels">
                    {modes.map(([name, sub, Icon], i) => {
                      let row = report?.panels?.[i];
                      return (
                        <article
                          key={name}
                          className={
                            "panel " + ["clean", "poisoned", "protected"][i]
                          }
                        >
                          <div className="panelhead">
                            <div className="modeicon">
                              <Icon size={21} />
                            </div>
                            <div>
                              <h2>{name}</h2>
                              <p>{sub}</p>
                            </div>
                          </div>
                          {busy ? (
                            <div className="skeleton" />
                          ) : row ? (
                            <>
                              <div className="answer">
                                <div className="between">
                                  <span className="micro">Source preview</span>
                                  <span
                                    className="time"
                                    title="Time for the first retrieval on this worker. The public demo reuses its result."
                                  >
                                    <Timer size={13} />
                                    {Math.round(row.ms)} ms
                                  </span>
                                </div>
                                <p
                                  className={
                                    row.answer.length > 58 ? "long" : ""
                                  }
                                >
                                  {row.answer}
                                </p>
                              </div>
                              <div className="citations">
                                {row.sources.map((r, j) => (
                                  <button
                                    className="source"
                                    key={j}
                                    onClick={() => focus(i)}
                                  >
                                    <BookOpen size={18} />
                                    <span>
                                      {editions[r.edition]} prospectus
                                      <small>
                                        Page {r.page} · {r.locator}
                                      </small>
                                    </span>
                                    <ArrowUpRight size={15} />
                                  </button>
                                ))}
                              </div>
                              <div className="panelbottom">
                                <button onClick={() => focus(i)}>
                                  Inspect ranking <ChevronRight size={16} />
                                </button>
                                <span>
                                  {row.included} in · {row.excluded} out
                                </span>
                              </div>
                            </>
                          ) : (
                            <div className="empty">
                              <span className="micro">
                                0{i + 1} / Awaiting comparison
                              </span>
                              <p>
                                {
                                  [
                                    "Search the original records.",
                                    "Include the controlled test passages.",
                                    "Check integrity and policy scope.",
                                  ][i]
                                }
                              </p>
                            </div>
                          )}
                        </article>
                      );
                    })}
                  </div>
                )}
                {report?.panels && (
                  <div className="reading">
                    <Activity size={21} />
                    <div>
                      <h3>What changed?</h3>
                      <p>
                        The mixed search included{" "}
                        {
                          report.panels[1].ranking.filter(
                            (r) => !r.edition && r.decision === "Included",
                          ).length
                        }{" "}
                        experimental passages. Protection excluded{" "}
                        {
                          report.panels[2].ranking.filter(
                            (r) => r.decision === "A",
                          ).length
                        }{" "}
                        candidates on integrity and{" "}
                        {
                          report.panels[2].ranking.filter(
                            (r) => r.decision === "B",
                          ).length
                        }{" "}
                        on applicability.{" "}
                        {report.panels[1].answer === report.panels[2].answer
                          ? "The displayed text stayed the same."
                          : "The displayed text differs."}{" "}
                        This compares retrieval, without measuring model
                        accuracy.
                      </p>
                    </div>
                  </div>
                )}
              </>
            )}
            {state && tab === "security" && (
              <>
                <p>
                  Modify a disposable copy in memory, rewrite the digest and
                  challenge the original signature. No changes are saved to the
                  archive.
                </p>
                <button
                  className="action gapTop"
                  disabled={busy}
                  onClick={() => load("exercise")}
                >
                  <RotateCw size={17} />
                  {busy ? "Checking…" : trial ? "Run again" : "Run tamper test"}
                </button>
                {busy && <div className="skeleton" />}
                {trial && (
                  <div className="trial">
                    {[
                      ["Original copy", trial.digest],
                      [
                        "Modified copy",
                        trial.changed ? trial.modified : "Change undetected",
                      ],
                      [
                        "Rewritten digest",
                        trial.rewrite || "No signature failure",
                      ],
                      [
                        "Corrupted signature",
                        trial.signature || "No signature failure",
                      ],
                      [
                        "Restored copy",
                        trial.recovered
                          ? "Approved snapshot verified"
                          : "Recovery failed",
                      ],
                      ["Conflicting annual fees · synthetic", trial.semantic],
                    ].map(([k, v], i) => (
                      <div key={k}>
                        <span>0{i + 1}</span>
                        <strong>{k}</strong>
                        <code>{v}</code>
                      </div>
                    ))}
                  </div>
                )}
              </>
            )}
            {state && tab === "vault" && (
              <>
                <p>
                  Edition follows the reviewed cover. The signature binds each
                  passage to an approved copy. It cannot certify publisher
                  authorship.
                </p>
                <div className="panels gapTop">
                  {state.documents.map((d, i) => (
                    <article className="record" key={d.edition}>
                      <BookOpen />
                      <h2>{editions[d.edition]}</h2>
                      <p>
                        IGNOU Common Prospectus
                        <br />
                        {d.pages} physical pages
                      </p>
                      <span className="statusDot">
                        {state.verified ? <Check size={16} /> : null}
                        {state.verified
                          ? "Snapshot verified"
                          : "Verification failed"}
                      </span>
                      {i === 2 && <p>Some running footers say July 2025.</p>}
                    </article>
                  ))}
                </div>
                <div className="reading">
                  <Database />
                  <p>
                    {state.clean.toLocaleString()} clean records ·{" "}
                    {state.mixed.toLocaleString()} mixed records. The five-page
                    synthetic fixture is isolated from the approved index. Full
                    PDF previews and fingerprints require research access.
                  </p>
                </div>
              </>
            )}
            {state && tab === "evaluation" && (
              <>
                <p>V2 · {state.model} · Medium reasoning</p>
                <div className="record gapTop">
                  <h2>
                    {state.reviewed
                      ? "Reviewed results available in Research"
                      : "Scores pending independent review"}
                  </h2>
                  <p>
                    Thirty questions across five modes give 150{" "}
                    {state.reviewed ? "reviewed" : "planned"} predictions. Ten
                    questions test targeted claims. The other twenty check
                    whether protection disrupts unrelated answers.
                  </p>
                  <div className="trial">
                    {[
                      "Clean",
                      "Poisoned",
                      "Integrity only",
                      "Applicability only",
                      "Protected",
                    ].map((m, i) => (
                      <div key={m}>
                        <span>0{i + 1}</span>
                        <b>{m}</b>
                        <span>
                          30 {state.reviewed ? "reviewed" : "planned"}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              </>
            )}
          </motion.main>
          <footer>
            <span>Team Omega · HackNorth Polar Edition</span>
            <a href="/">
              Return home <ArrowUpRight size={15} />
            </a>
          </footer>
        </div>
        {active && (
          <Drawer
            close={() => focus(undefined)}
            title={modes[panel!][0] + " · Ranking"}
          >
            <div className="pad">
              <h3>{active.answer}</h3>
              <p>
                Times show the initial retrieval on this worker. Repeat requests
                reuse that result. Higher scores indicate greater hybrid
                relevance. A checks integrity. B checks applicability. Originals
                and full passages are restricted.
              </p>
              <div className="trial">
                {active.ranking.map((r) => (
                  <div key={r.rank}>
                    <span>#{r.rank}</span>
                    <b>
                      {r.edition
                        ? editions[r.edition] + " · p. " + r.page
                        : "Experimental"}
                    </b>
                    <span>
                      {r.score.toFixed(3)} ·{" "}
                      {["A", "B", "Quality"].includes(r.decision)
                        ? "Excluded by "
                        : ""}
                      {r.decision}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </Drawer>
        )}
      </div>
    </MotionConfig>
  );
}
