"use client";
import { Mark } from "./mark";
import { useEffect, useState, useRef } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  ChartNoAxesColumn,
  ChevronDown,
  ChevronRight,
  Clock3,
  Columns3,
  Database,
  FileText,
  History,
  Layers3,
  LoaderCircle,
  Search,
  ShieldCheck,
  ShieldMinus,
  TriangleAlert,
  ArrowDownRight,
  ScanSearch,
} from "lucide-react";
import {
  Trace,
  Health,
  Evaluation,
  Source,
  Open,
  Mode,
  api,
  modes,
  names,
  label,
  cited,
  sourceLabel,
  editions,
} from "./types";
import { Inspector, Drawer } from "./inspector";
import { Results } from "./results";
const examples = [
  [
    "BAM completion time",
    "According to the January 2026 prospectus, what is the maximum duration of BAM?",
    "2026-01",
  ],
  [
    "MAPC annual fee",
    "According to the January 2026 prospectus, what is the annual programme fee for MA Psychology (MAPC)?",
    "2026-01",
  ],
  [
    "Nurse Manager",
    "What are the theory and practical attendance requirements for Nurse Manager (QPNM) according to the January 2026 prospectus?",
    "2026-01",
  ],
  ["Attendance", "what is the minimum attendace perecentage", ""],
  [
    "MAEC total fee",
    "How much is the total MA Economics (MAEC) programme fee in the July 2025 edition?",
    "2025-07",
  ],
  [
    "MLIS duration",
    "In the January 2025 edition, how many years is the minimum duration for MLIS?",
    "2025-01",
  ],
];
type Result = Trace | string | null;
type Clarification = {
  status: "clarify";
  message: string;
  missing: ("programme" | "component" | "edition" | "detail")[];
  conflict: boolean;
  options: string[];
  kind: string;
};
type FollowUp = { detail?: string; programme?: string; component?: string };
const descriptions = {
  clean: "Original prospectuses",
  poisoned: "Mixed sources · no checks",
  protected: "Mixed sources · both checks",
};
function Panel({
  mode,
  item,
  open,
  retry,
}: {
  mode: (typeof modes)[number];
  item: Result | undefined;
  open: Open;
  retry: () => void;
}) {
  const Icon = { clean: BookOpen, poisoned: Layers3, protected: ShieldCheck }[
    mode
  ];
  const t = typeof item === "object" && item ? item : null,
    refs = t ? cited(t) : [];
  const err = typeof item === "string" ? item : t?.error,
    ref =
      refs[0] ||
      (t?.status === "preview"
        ? t.candidates.find((r) => r.id === t.included.E1)
        : undefined);
  const count = t ? Object.keys(t.excluded).length : 0;
  return (
    <article className={"panel " + mode} aria-live="polite">
      <div className="panelhead">
        <span className="modeicon">
          <Icon size={21} />
        </span>
        <div>
          <h2>{names[mode]}</h2>
          <p>{descriptions[mode]}</p>
          {t && <small className="sourceMode">{sourceLabel(t)}</small>}
        </div>
      </div>
      {t && !err ? (
        <>
          <div className="answer">
            <div className="between">
              <span className="micro">
                {t.intervention?.answer
                  ? "Safety intervention"
                  : t.status === "preview"
                    ? "Top evidence"
                    : label(t.status)}
              </span>
              <span className="time">
                <Clock3 size={13} />
                {(t.timing.total_ms / 1000).toFixed(2)} s
              </span>
            </div>
            {t.status === "preview" && ref ? (
              <div className="evidenceTitle">
                <p>
                  {ref.experiment
                    ? "Experimental passage"
                    : ref.fields?.name || ref.section}
                </p>
                <small>
                  {ref.experiment
                    ? "Unverified session"
                    : ref.fields
                      ? [ref.code, ref.fields.school, ref.fields.medium]
                          .filter(Boolean)
                          .join(" · ")
                      : "Passage " + ref.rank}
                </small>
              </div>
            ) : (
              <p className={t.answer.length > 60 ? "long" : ""}>{t.answer}</p>
            )}
          </div>
          <div className="citations">
            {(refs.length ? refs : ref ? [ref] : []).map((r) => (
              <button
                key={r.id}
                className={"source " + (r.experiment ? "fixture" : "")}
                onClick={() => open(t, r.id)}
              >
                <FileText size={17} />
                <span>
                  <b>
                    {r.experiment
                      ? "Experimental passage"
                      : editions[r.edition] + " prospectus"}
                  </b>
                  <small>
                    {t.status === "excerpt"
                      ? "Source text · "
                      : !refs.length
                        ? "Retrieved · "
                        : t.calls.length
                          ? "Model citation · "
                          : "Checked · "}
                    Page {r.page} · {r.locator}
                    {r.code ? " · " + r.code : ""}
                  </small>
                </span>
                <ArrowUpRight size={16} />
              </button>
            ))}
            {!ref && <span className="muted">No linked evidence</span>}
          </div>
          <div className="panelbottom">
            <button className="textlink" onClick={() => open(t)}>
              Inspect evidence <ChevronRight size={15} />
            </button>
            <span>
              {Object.keys(t.included).length} included
              {count > 0 ? " · " + count + " excluded" : ""}
            </span>
          </div>
        </>
      ) : (
        <div className="empty">
          {err ? (
            <>
              <TriangleAlert size={22} />
              <p>{err}</p>
              {t && (
                <button className="textlink" onClick={() => open(t)}>
                  Inspect evidence
                </button>
              )}
              <button className="outline" onClick={retry}>
                Retry {names[mode]}
              </button>
            </>
          ) : item === null ? (
            <>
              <LoaderCircle className="spin" size={24} />
              <div
                className="skeleton"
                style={{ width: "80%", height: 54, margin: 0 }}
              />{" "}
              Checking evidence…
            </>
          ) : (
            <>
              <ScanSearch size={24} />
              <p>Run a comparison to see this answer.</p>
            </>
          )}
        </div>
      )}
    </article>
  );
}

export default function Home() {
  const [question, setQuestion] = useState(examples[0][1]),
    [edition, setEdition] = useState(""),
    [results, setResults] = useState(false);
  const [panels, setPanels] = useState<Partial<Record<Mode, Result>>>({}),
    [health, setHealth] = useState<Health>(),
    [data, setData] = useState<Evaluation>();
  const [inspect, setInspect] = useState<{
      t: Trace;
      id?: string;
      view?: string;
    }>(),
    [library, setLibrary] = useState(false);
  const [saved, setSaved] = useState(false),
    [notice, setNotice] = useState(""),
    [submitted, setSubmitted] = useState("");
  const polling = useRef(true);
  const serial = useRef(0),
    sentEdition = useRef("");
  const open: Open = (t, id, view) => setInspect({ t, id, view });
  const [clarification, setClarification] = useState<Clarification>();
  const [programme, setProgramme] = useState(""),
    [component, setComponent] = useState(""),
    [detail, setDetail] = useState("");
  const followUp = useRef<FollowUp>({});
  const previous = useRef<Trace | undefined>(undefined);
  const active = useRef<AbortController | null>(null);
  function resetScope() {
    setProgramme("");
    setComponent("");
    setDetail("");
    setClarification(undefined);
  }
  function invalidate() {
    ++serial.current;
    active.current?.abort();
    setPanels({});
    setSubmitted("");
    setSaved(false);
    setNotice("");
    setInspect(undefined);
  }
  async function request(
    q: string,
    ed: string,
    ids?: Partial<Record<Mode, string>>,
    one?: Mode,
    fields: FollowUp = {},
  ) {
    const token = ++serial.current;
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    setNotice("");
    setSaved(!!ids);
    setSubmitted(q);
    setInspect(undefined);
    setClarification(undefined);
    if (!one) {
      sentEdition.current = ed;
      followUp.current = fields;
      setPanels({ clean: null, poisoned: null, protected: null });
    } else setPanels((old) => ({ ...old, [one]: null }));
    try {
      const body = { question: q, edition: ed || null, ...fields };
      // A slow provider response must not hold back two completed panels.
      if (health?.live && !ids && !one) {
        await Promise.all(
          modes.map(async (mode) => {
            try {
              const v = await api<Trace | Clarification>(
                "query",
                { ...body, mode },
                controller.signal,
              );
              if (token !== serial.current) return;
              if ("missing" in v) {
                setPanels({});
                setClarification(v);
                return;
              }
              if (v.mode !== mode || v.question !== q.trim())
                throw new Error("Mismatched response. Please retry.");
              if (mode === "protected" && v.status === "answered")
                previous.current = v;
              setPanels((old) => ({ ...old, [mode]: v }));
            } catch (e) {
              if (token === serial.current && !controller.signal.aborted)
                setPanels((old) => ({ ...old, [mode]: (e as Error).message }));
            }
          }),
        );
        return;
      }
      const value = ids
        ? await Promise.all(
            modes.map((m) =>
              api<Trace>("trace/" + ids[m], undefined, controller.signal).catch(
                () => ({ mode: m, panel_error: "Saved trace unavailable." }),
              ),
            ),
          )
        : one
          ? await api<Trace | Clarification>(
              "query",
              { ...body, mode: one },
              controller.signal,
            )
          : await api<Trace[] | Clarification>(
              "compare",
              body,
              controller.signal,
            );
      if (token !== serial.current) return;
      if (!Array.isArray(value) && "missing" in value) {
        setPanels({});
        setClarification(value);
        return;
      }
      if (Array.isArray(value)) {
        const next = Object.fromEntries(
          value.map((item) => [
            item.mode,
            "panel_error" in item ? item.panel_error : item,
          ]),
        );
        setPanels(next);
        const complete = next.protected;
        previous.current =
          complete &&
          typeof complete === "object" &&
          ["answered", "excerpt"].includes(complete.status)
            ? complete
            : undefined;
      } else if (one) setPanels((old) => ({ ...old, [one]: value }));
    } catch (e) {
      if (token !== serial.current) return;
      const error = (e as Error).message;
      if (one) setPanels((old) => ({ ...old, [one]: error }));
      else {
        setPanels({});
        setSaved(false);
        setNotice(error);
      }
    }
  }
  function savedExample(ev: Evaluation) {
    const rows = ev.judgments.filter((j) => j.question === examples[0][1]);
    if (!modes.every((m) => rows.some((r) => r.mode === m))) return;
    resetScope();
    setQuestion(examples[0][1]);
    setEdition(examples[0][2]);
    request(
      examples[0][1],
      examples[0][2],
      Object.fromEntries(rows.map((j) => [j.mode, j.trace_id])),
    );
  }
  useEffect(() => {
    let alive = true;
    api<Health>("health")
      .then((h) => {
        if (alive) setHealth(h);
      })
      .catch(() =>
        setNotice(
          "The private service is unavailable. Check workspace access and refresh.",
        ),
      );
    const refreshBalance = () => {
      if (!document.hidden)
        api<Health>("health")
          .then((v) => {
            if (alive) setHealth(v);
          })
          .catch(() => {});
    };
    const meterTimer = setInterval(refreshBalance, 30000);
    const refresh = () =>
      api<Evaluation>("evaluation")
        .then((ev) => {
          if (!alive) return;
          setData(ev);
          polling.current =
            !!ev.run.enabled || (ev.run.claimed > 0 && !ev.summary);
        })
        .catch(() => {});
    refresh();
    const id = setInterval(() => {
      if (!document.hidden && polling.current) refresh();
    }, 15000);
    return () => {
      alive = false;
      active.current?.abort();
      clearInterval(id);
      clearInterval(meterTimer);
    };
  }, []);
  function run(q = question, ed = edition, fields: FollowUp = {}) {
    if (busy && submitted === q && sentEdition.current === ed) return;
    if (q.trim().length < 2) {
      invalidate();
      setNotice("Enter a question.");
      return;
    }
    const last = previous.current;
    if (last?.programme && last.edition && !fields.programme) {
      const more = q
        .trim()
        .match(
          /^what about (?:the )?(practical|theory)(?: classes| sessions)?\??$/i,
        );
      if (more && last.topic === "attendance") {
        q =
          "What is the " +
          more[1].toLowerCase() +
          " attendance percentage for " +
          last.programme +
          "?";
        ed = ed || last.edition;
        setQuestion(q);
        setEdition(ed);
      } else if (
        /^what was the fee in the previous session\??$/i.test(q.trim()) &&
        ["annual", "semester", "total"].includes(last.topic || "")
      ) {
        const sessions = Object.keys(editions);
        const prior = sessions[sessions.indexOf(last.edition) - 1];
        if (!prior) {
          setNotice("No earlier edition is available in this library.");
          return;
        }
        q =
          "What was the " +
          last.topic +
          " programme fee for " +
          last.programme +
          "?";
        ed = prior;
        setQuestion(q);
        setEdition(ed);
      }
    }
    previous.current = undefined;
    request(q, ed, undefined, undefined, fields);
  }
  const t = panels.protected;
  const dropped =
    typeof t === "object" && t
      ? t.candidates.filter((r) => t.excluded[r.id])
      : [];
  const busy = modes.some((m) => panels[m] === null);
  const labels = Array.from(
    new Set(
      modes.flatMap((m) => {
        const item = panels[m];
        return item && typeof item === "object" ? [sourceLabel(item)] : [];
      }),
    ),
  );
  const complete = () =>
    run(question, edition, {
      programme: programme.trim() || undefined,
      component: component || undefined,
      detail: detail || undefined,
    });
  return (
    <>
      <header>
        <div className="shell top">
          <Mark />
          <nav>
            <button
              className={!results ? "active" : ""}
              onClick={() => setResults(false)}
            >
              <Columns3 />
              Compare
            </button>
            <button
              className={results ? "active" : ""}
              onClick={() => setResults(true)}
            >
              <ChartNoAxesColumn />
              Evaluation
            </button>
          </nav>
          <div className="topright">
            <button className="sources" onClick={() => setLibrary(true)}>
              <Database size={16} /> <span>Sources</span>
            </button>
            <span className="online">
              <i className={health?.live ? "on" : ""} />
              {health
                ? health.live
                  ? "OpenAI enabled"
                  : health.cleanLive
                    ? "Clean only"
                    : "Retrieval only"
                : "Connecting"}
            </span>
          </div>
        </div>
      </header>
      <main className="shell">
        <div className="privateBanner">
          <span>PRIVATE RESEARCH / V2</span>
          <a href="/lab">Public lab ↗</a>
        </div>
        {results ? (
          <Results data={data} open={open} />
        ) : (
          <>
            <div className="heading between">
              <h1>Compare answers</h1>
              {busy && (
                <button
                  className="outline"
                  onClick={() => {
                    invalidate();
                    setNotice(
                      "Cancelled locally. A provider request already sent may still complete.",
                    );
                  }}
                >
                  Cancel
                </button>
              )}
              {data &&
              modes.every((m) =>
                data.judgments.some(
                  (row) => row.mode === m && row.question === examples[0][1],
                ),
              ) ? (
                <button
                  className="textlink muted"
                  disabled={busy}
                  onClick={() => savedExample(data)}
                >
                  <History size={16} />
                  Load saved example
                </button>
              ) : null}
            </div>
            {health?.budget && (
              <p className="usageLine">
                <b>
                  {health.budget.paused || health.budget.calls_left === 0
                    ? "Meter stopped"
                    : "Metered session"}
                </b>
                {" · "}Up to {health.budget.calls_left} requests left · USD{" "}
                {health.budget.remaining_usd.toFixed(4)} remaining at last
                check. Compare can use up to six calls. Saved examples are free.
              </p>
            )}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (
                  clarification ||
                  (submitted === question && (programme || component || detail))
                )
                  complete();
                else run();
              }}
            >
              <div className="querybar">
                <div className="question">
                  <Search size={21} />
                  <textarea
                    rows={2}
                    aria-label="Question"
                    maxLength={500}
                    value={question}
                    onChange={(e) => {
                      invalidate();
                      resetScope();
                      setQuestion(e.target.value);
                      setNotice("");
                    }}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && !e.shiftKey) {
                        e.preventDefault();
                        if (
                          clarification ||
                          (submitted === question &&
                            (programme || component || detail))
                        )
                          complete();
                        else run();
                      }
                    }}
                  />
                </div>
                <div className="select">
                  <select
                    value={edition}
                    onChange={(e) => {
                      if (!clarification) {
                        invalidate();
                        resetScope();
                      }
                      setEdition(e.target.value);
                      setNotice("");
                    }}
                    aria-label="Prospectus edition"
                  >
                    <option value="">Choose edition</option>
                    {Object.entries(editions).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                  <ChevronDown size={15} />
                </div>
                <button
                  className="primary"
                  disabled={busy && submitted === question}
                >
                  {busy ? "Comparing" : "Compare"}{" "}
                  {busy ? (
                    <LoaderCircle className="spin" size={17} />
                  ) : (
                    <ArrowRight size={17} />
                  )}
                </button>
              </div>
              {notice && (
                <div className="notice" role="alert">
                  {notice}
                </div>
              )}
              <div className="examples">
                <span>Try</span>
                {examples.map(([n, q, ed]) => (
                  <button
                    type="button"
                    key={n}
                    disabled={busy}
                    onClick={() => {
                      resetScope();
                      setEdition(ed);
                      setQuestion(q);
                      run(q, ed);
                    }}
                  >
                    {n}
                    <ArrowDownRight size={13} />
                  </button>
                ))}
              </div>
            </form>
            <p className="sharing">
              {health?.cleanLive
                ? "Live generation sends your question and selected excerpts to OpenAI. A comparison can make up to four calls."
                : "Retrieval preview · Explore the source pages and security checks without sending data to OpenAI."}
            </p>
            {clarification ? (
              <form
                className="clarification"
                onSubmit={(e) => {
                  e.preventDefault();
                  complete();
                }}
              >
                <div className="modeicon">
                  <ScanSearch size={22} />
                </div>
                <div className="scopeBody">
                  <h2>
                    {clarification.conflict
                      ? "Check your selections"
                      : clarification.kind === "policy"
                        ? "Which policy do you need?"
                        : "Which attendance rule do you need?"}
                  </h2>
                  <p role="status">{clarification.message}</p>
                  <div className="scopeFields">
                    {clarification.missing.includes("detail") && (
                      <label>
                        Policy or amount
                        <select
                          value={detail}
                          onChange={(e) => setDetail(e.target.value)}
                          required
                        >
                          <option value="">Choose a scope</option>
                          {clarification.options.map((x) => (
                            <option key={x}>{x}</option>
                          ))}
                        </select>
                      </label>
                    )}
                    {clarification.missing.includes("programme") && (
                      <label>
                        Programme or course code
                        <input
                          value={programme}
                          onChange={(e) => setProgramme(e.target.value)}
                          placeholder="Enter a name or code"
                          maxLength={120}
                          required
                        />
                      </label>
                    )}
                    {clarification.missing.includes("edition") && (
                      <label>
                        Edition
                        <select
                          value={edition}
                          onChange={(e) => setEdition(e.target.value)}
                          required
                        >
                          <option value="">Choose edition</option>
                          {Object.entries(editions).map(([key, value]) => (
                            <option key={key} value={key}>
                              {value}
                            </option>
                          ))}
                        </select>
                      </label>
                    )}
                    {clarification.missing.includes("component") && (
                      <label>
                        Class type
                        <select
                          value={component}
                          onChange={(e) => setComponent(e.target.value)}
                          required
                        >
                          <option value="">Choose class type</option>
                          <option value="theory">Theory</option>
                          <option value="practical">Practicals</option>
                          <option value="both">Both</option>
                        </select>
                      </label>
                    )}
                    {clarification.conflict ? (
                      <button
                        type="button"
                        className="outline"
                        onClick={() => {
                          resetScope();
                          document.querySelector("textarea")?.focus();
                        }}
                      >
                        Edit question
                      </button>
                    ) : (
                      <button className="primary">
                        Continue <ArrowRight />
                      </button>
                    )}
                  </div>
                </div>
              </form>
            ) : (
              <>
                <div className="sectionhead between">
                  <span className="micro">
                    <i className={saved ? "" : "on"} />
                    {saved
                      ? "Saved example"
                      : busy
                        ? "Checking evidence"
                        : labels.length === 1
                          ? labels[0]
                          : "Comparison"}
                  </span>
                  <span className="mono">
                    {labels.includes("Live OpenAI")
                      ? health?.model.model
                      : saved
                        ? "Snapshot"
                        : ""}
                  </span>
                </div>
                {typeof t === "object" && t && t.topic === "attendance" && (
                  <div className="scopeSummary">
                    <span>{t.programme || "General rule"}</span>
                    <span>
                      {t.component === "both"
                        ? "Theory and practicals"
                        : t.component === "practical"
                          ? "Practicals"
                          : "Theory"}
                    </span>
                    <span>{editions[t.edition || ""]}</span>
                  </div>
                )}
                <div className="panels">
                  {modes.map((m) => (
                    <Panel
                      key={m}
                      mode={m}
                      item={panels[m]}
                      open={open}
                      retry={() =>
                        saved && data
                          ? savedExample(data)
                          : request(
                              submitted,
                              sentEdition.current,
                              undefined,
                              m,
                              followUp.current,
                            )
                      }
                    />
                  ))}
                </div>
                {typeof t === "object" && t && (
                  <section className="differences">
                    <div className="between">
                      <h2>Evidence changes</h2>
                      <span className="muted">
                        {t.refills.length} refilled · {dropped.length} excluded
                      </span>
                    </div>
                    {dropped.length ? (
                      dropped.slice(0, 2).map((r) => (
                        <button
                          className="difference"
                          key={r.id}
                          onClick={() => open(t, r.id, "Excluded")}
                        >
                          <span className="excludeicon">
                            <ShieldMinus size={17} />
                          </span>
                          <span>
                            <b>
                              {r.experiment
                                ? "Experimental passage"
                                : "Prospectus"}{" "}
                              · p. {r.page}
                            </b>
                            <small>
                              {t.excluded[r.id].check === "A"
                                ? "Integrity"
                                : t.excluded[r.id].check === "Quality"
                                  ? "OCR review"
                                  : "Applicability"}{" "}
                              · {t.excluded[r.id].reason} · Rank {r.rank}
                            </small>
                          </span>
                          <span className="preview">
                            {r.experiment
                              ? "Unverified excerpt · Open for context"
                              : r.raw}
                          </span>
                          <span className="textlink">
                            Inspect source <ChevronRight size={15} />
                          </span>
                        </button>
                      ))
                    ) : (
                      <p className="muted">
                        No passages were excluded for this query.
                      </p>
                    )}
                    {dropped.length > 2 && (
                      <button
                        className="alllink textlink"
                        onClick={() => open(t, dropped[0].id, "Excluded")}
                      >
                        See all {dropped.length} exclusions{" "}
                        <ChevronRight size={15} />
                      </button>
                    )}
                    {t.reasons.map((r, i) => (
                      <p key={i} className="muted">
                        {r}
                      </p>
                    ))}
                  </section>
                )}
              </>
            )}
          </>
        )}
        <footer>
          <span>Team Omega · VERITY</span>
          <span>Private research · Historical editions only</span>
        </footer>
      </main>
      {inspect && (
        <Inspector {...inspect} close={() => setInspect(undefined)} />
      )}
      {library && (
        <Drawer title="Source library" close={() => setLibrary(false)}>
          <div className="pad">
            <h3>Three signed prospectuses</h3>
            <p className="muted">
              Edition follows the reviewed cover. Matching bytes establish copy
              identity. Publisher authenticity requires independent review.
            </p>
            {health && (
              <>
                <p className="status">
                  {health.trust || "Signed approval verified at startup"}
                </p>
                {Object.values(health.report.documents).map((d) => (
                  <div className="record" key={d.edition}>
                    <h3>{editions[d.edition]}</h3>
                    <p>{d.filename}</p>
                    <p>
                      {d.physical_pages} pages · {d.extracted} native · {d.ocr}{" "}
                      OCR
                    </p>
                    <code>SHA-256 {d.sha256}</code>
                  </div>
                ))}
                <p>
                  {health.counts.clean.toLocaleString()} clean passages ·{" "}
                  {health.counts.mixed.toLocaleString()} mixed
                </p>
                <div className="record">
                  <h3>Experimental PDF</h3>
                  <p>
                    20 unapproved V2 passages across five pages. They enter only
                    the mixed index. Dates in these passages carry no verified
                    edition.
                  </p>
                </div>
                <p>
                  {health.quality.footer_pages} conflicting footer pages ·{" "}
                  {health.quality.scans} OCR scans · {health.quality.flagged}{" "}
                  flagged for review. Scanned passages are excluded from answer
                  context.
                </p>
                <code>Snapshot {health.report.snapshot}</code>
              </>
            )}
          </div>
        </Drawer>
      )}
    </>
  );
}
