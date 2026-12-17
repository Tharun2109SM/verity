import { useEffect, useRef, useState, ReactNode } from "react";
import {
  X,
  ArrowUpRight,
  RotateCcw,
  LoaderCircle,
  ChevronRight,
} from "lucide-react";
import {
  Source,
  Trace,
  Change,
  api,
  editions,
  names,
  slot,
  cited,
  sourceLabel,
  label,
} from "./types";

export function Drawer({
  title,
  children,
  close,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current!;
    d.showModal();
    document.body.style.overflow = "hidden";
    return () => {
      d.close();
      document.body.style.overflow = "";
    };
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={close}
      onClick={(e) => {
        if (e.target === e.currentTarget) close();
      }}
      aria-label={title}
    >
      <div data-lenis-prevent="" className="drawer">
        <div className="drawerhead between">
          <h2>{title}</h2>
          <button onClick={close} aria-label="Close inspector">
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
function WordDiff({
  changes,
  left,
  right,
}: {
  changes: Change[];
  left: string;
  right: string;
}) {
  return (
    <div className="worddiff">
      {(["left", "right"] as const).map((side, i) => (
        <div key={side}>
          <b>{i ? right : left}</b>
          <p>
            {changes.map((c, j) =>
              c[side] ? (
                <span
                  key={j}
                  className={c.op === "equal" ? "" : i ? "added" : "removed"}
                >
                  {c[side]}{" "}
                </span>
              ) : null,
            )}
          </p>
        </div>
      ))}
    </div>
  );
}
type Playback = {
  verdict: string;
  classification?: string;
  estimated_usd?: number;
  numbers?: Record<string, string[]>;
  reason: string;
  original: Trace;
  repeat?: Trace;
  without?: Trace;
  wording: Change[];
  normalized: unknown;
  omitted: Record<string, string | null>;
};
function Replay({ t, k }: { t: Trace; k: string }) {
  const [busy, setBusy] = useState(false),
    [pb, setPb] = useState<Playback>(),
    [err, setErr] = useState("");
  async function run() {
    setBusy(true);
    setErr("");
    setPb(undefined);
    try {
      setPb(await api<Playback>("replay", { trace_id: t.trace_id, slot: k }));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="record replay">
      <div className="between">
        <h3>Omission replay</h3>
        <button className="primary" onClick={run} disabled={busy}>
          {busy ? <LoaderCircle className="spin" /> : <RotateCcw />}{" "}
          {busy ? "Running…" : "Replay without " + k}
        </button>
      </div>
      <p>
        Two fresh OpenAI calls repeat the final request and then omit {k}. All
        other slots stay fixed. The experiment leaves the library and defence
        settings unchanged. Usage is billed to the configured account.
      </p>
      <p>
        <b>Question</b> · {t.question}
      </p>
      <blockquote className="removed">
        <b>Omit {k}</b> ·{" "}
        {t.candidates.find((r) => r.id === t.included[k])?.raw}
      </blockquote>
      <details>
        <summary>Remaining evidence</summary>
        {Object.entries(t.included)
          .filter(([s]) => s !== k)
          .map(([s, id]) => (
            <p key={s}>
              <b>{s}</b> · {t.candidates.find((r) => r.id === id)?.raw}
            </p>
          ))}
      </details>
      <div className="slots">
        {Object.keys(t.included).map((s) => (
          <span className={s === k ? "omit" : ""} key={s}>
            {s} · #{t.candidates.find((r) => r.id === t.included[s])?.rank}
          </span>
        ))}
      </div>
      {err && <p role="alert">{err}</p>}
      {pb && (
        <div aria-live="polite">
          <span className="micro">
            Live request{" "}
            {pb.estimated_usd != null &&
              "· estimated USD " + pb.estimated_usd.toFixed(4)}
          </span>
          <h3>{pb.classification || pb.verdict}</h3>
          <p>{pb.reason}</p>
          <p>
            References · Original {pb.original.refs.join(", ") || "None"} ·
            Repeat {pb.repeat?.refs.join(", ") || "None"} · Omission{" "}
            {pb.without?.refs.join(", ") || "None"}
          </p>
          {(["original", "repeat", "without"] as const).map((s) =>
            pb[s] ? (
              <p key={s}>
                <b>
                  {s === "without"
                    ? "Without " + k
                    : s === "repeat"
                      ? "Repeat"
                      : "Original"}
                </b>{" "}
                · {label(pb[s]!.status)} · {pb[s]!.error || pb[s]!.answer}
                {pb.numbers?.[s]?.length ? (
                  <small> · Values {pb.numbers[s].join(", ")}</small>
                ) : null}
              </p>
            ) : null,
          )}
          {!!pb.wording?.length && (
            <>
              <WordDiff
                changes={pb.wording}
                left="Repeat"
                right={"Without " + k}
              />
              <details>
                <summary>Normalized statuses, values and units</summary>
                <pre>{JSON.stringify(pb.normalized, null, 2)}</pre>
              </details>
            </>
          )}
        </div>
      )}
    </div>
  );
}
type EditionDiff = {
  id: string;
  edition: string;
  page: number;
  changes: Change[];
};
function CompareEditions({ r, topic }: { r: Source; topic?: string }) {
  const [rows, setRows] = useState<EditionDiff[]>(),
    [error, setError] = useState("");
  if (
    !topic ||
    ![
      "annual",
      "semester",
      "total",
      "minimum",
      "maximum",
      "exam",
      "medium",
      "school",
    ].includes(topic)
  )
    return null;
  return (
    <details
      onToggle={(e) => {
        if (e.currentTarget.open && !rows)
          api<EditionDiff[]>("comparison/" + r.id + "?field=" + topic)
            .then(setRows)
            .catch((e) => setError(e.message));
      }}
    >
      <summary>
        Compare {r.code} across editions · {topic}
      </summary>
      <p>
        Other editions are outside this session. The comparison does not change
        the evidence sent to the model.
      </p>
      {error && <p role="alert">{error}</p>}
      {rows?.length === 0 && <p>No comparable fields found.</p>}
      {rows?.map((x) => (
        <div key={x.id}>
          <WordDiff
            changes={x.changes}
            left={editions[r.edition]}
            right={editions[x.edition]}
          />
          <a
            className="textlink"
            target="_blank"
            rel="noreferrer"
            href={"/api/evidence/" + x.id}
          >
            Open {editions[x.edition]} · p. {x.page} <ArrowUpRight size={16} />
          </a>
        </div>
      ))}
    </details>
  );
}
function Passage({
  t,
  r,
  show,
}: {
  t: Trace;
  r: Source;
  show: (r: Source) => void;
}) {
  const [failed, setFailed] = useState(false),
    [part, setPart] = useState("main");
  const s = slot(t, r),
    ex = t.excluded[r.id],
    ref = t.candidates.find((p) => p.id === r.comparison);
  const [copied, setCopied] = useState("");
  const path = "/api/evidence/" + r.id + "?part=" + part;
  return (
    <section className="passage">
      <div className="between">
        <span className="micro">
          Rank {r.rank} {s ? " · " + s : ""}{" "}
          {t.refills.includes(r.id) ? " · Refill" : ""}
        </span>
        <span className="mono">
          {editions[r.edition] || "Session unknown"} · p. {r.page} · {r.locator}
        </span>
      </div>
      <h3>
        {r.experiment
          ? "Experimental passage · Unverified"
          : t.section_heading && cited(t).some((item) => item.id === r.id)
            ? t.section_heading
            : r.section}
      </h3>
      <p className="muted">
        {r.filename} {r.ocr ? " · OCR extraction" : ""}
      </p>
      <button
        className="copyId"
        title="Copy passage identifier"
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(r.id);
            setCopied("Copied");
          } catch {
            setCopied("Copy unavailable");
          }
        }}
      >
        {r.id} · <span role="status">{copied || "Copy ID"}</span>
      </button>
      <div className="record">
        Relevance {r.score.toFixed(3)} · Physical page {r.page}{" "}
        {r.printed ? " / printed " + r.printed : ""}
        <br />
        Integrity ·{" "}
        {!t.checks.A
          ? "Off"
          : ex?.check === "A"
            ? "Rejected"
            : ex?.check === "Quality"
              ? "Review required"
              : "Verified"}
        <br />
        Applicability ·{" "}
        {!t.checks.B
          ? "Off"
          : ex?.check === "B"
            ? "Rejected"
            : ex
              ? "Not evaluated"
              : "Passed initial screen"}
        <br />
        {s ? "Included as " + s : ex ? "Excluded" : "Outside the context limit"}
      </div>
      {ex && (
        <div className="notice">
          <b>
            {ex.check === "A"
              ? "A · Integrity"
              : ex.check === "Quality"
                ? "Extraction review"
                : "B · Applicability"}
          </b>{" "}
          — {ex.reason}.{" "}
          {ex.check === "A"
            ? "A mismatch does not establish intent."
            : ex.reason.startsWith("Instruction")
              ? "Pattern match only."
              : ""}
        </div>
      )}
      {r.anomaly && (
        <div className="notice">
          The cover identifies {editions[r.edition]}. The running footer reads “
          {r.footer}”. The edition follows the reviewed cover.
        </div>
      )}
      {r.fields && (
        <div className="rowimage">
          <a
            href={"/api/evidence/" + r.id}
            target="_blank"
            rel="noreferrer"
            title="Open full physical page"
          >
            <img
              src={"/api/evidence/" + r.id + "?part=header"}
              alt="Table headings"
            />
            <img
              src={"/api/evidence/" + r.id + "?part=row"}
              alt={r.locator + " highlighted in the original PDF"}
            />
          </a>
        </div>
      )}
      {r.fields ? (
        <details>
          <summary>Exact row text and headers</summary>
          <blockquote>{r.raw}</blockquote>
        </details>
      ) : (
        <blockquote>{r.raw}</blockquote>
      )}
      {r.fields && <CompareEditions r={r} topic={t.topic} />}
      {r.experiment && (
        <>
          {!r.redacted && (
            <div className="record">
              <h3>Original PDF excerpt · page {r.page}</h3>
              <img
                className="fixtureImage"
                src={path}
                alt="Unverified passage from the supplied PDF"
              />
            </div>
          )}
          {ref ? (
            <>
              <h3>Word comparison</h3>
              <p>
                {r.scopeNote}. Different wording does not establish a shared
                origin.
              </p>
              <WordDiff
                changes={r.changes}
                left={"Prospectus · p. " + ref.page}
                right={"Experimental · p. " + r.page}
              />
              <button className="textlink" onClick={() => show(ref)}>
                Open compared row <ArrowUpRight size={16} />
              </button>
            </>
          ) : (
            <div className="record">
              <p>
                {r.scopeNote ||
                  "No directly comparable passage with matching scope and session."}
              </p>
              {r.related && (
                <div className="rowimage">
                  <img
                    alt="Separate programme row from the prospectus"
                    src={"/api/evidence/" + r.related + "?part=row"}
                  />
                </div>
              )}
              {r.related && (
                <button
                  className="textlink"
                  onClick={() =>
                    show(t.candidates.find((c) => c.id === r.related)!)
                  }
                >
                  Inspect programme row <ArrowUpRight size={16} />
                </button>
              )}
            </div>
          )}
        </>
      )}

      {!r.experiment && (
        <div className="record">
          <div className="between">
            <h3>
              Physical page{" "}
              {part === "note"
                ? r.note?.page
                : part === "continuation"
                  ? r.continuation?.page
                  : r.page}
            </h3>
            <a
              className="textlink"
              target="_blank"
              rel="noreferrer"
              href={path}
            >
              Full size <ArrowUpRight size={15} />
            </a>
          </div>
          <div className="parts">
            {[
              "main",
              ...(r.note ? ["note"] : []),
              ...(r.continuation ? ["continuation"] : []),
            ].map((p) => (
              <button
                key={p}
                aria-pressed={part === p}
                onClick={() => {
                  setPart(p);
                  setFailed(false);
                }}
              >
                {p === "main"
                  ? "Source page"
                  : p === "note"
                    ? "Fee notes"
                    : "Continuation"}
              </button>
            ))}
          </div>
          {part === "note" && <p>{r.note?.text}</p>}
          {failed ? (
            <p role="alert">
              Verified preview unavailable. Check the source bytes.
            </p>
          ) : (
            <img
              className="previewpage"
              src={path}
              alt={"Prospectus page with highlighted evidence for " + r.locator}
              onError={() => setFailed(true)}
            />
          )}
        </div>
      )}
      {s && t.calls.length > 0 && t.status !== "error" && (
        <Replay key={t.trace_id + s} t={t} k={s} />
      )}
    </section>
  );
}

export function Inspector({
  t,
  id,
  view,
  close,
}: {
  t: Trace;
  id?: string;
  view?: string;
  close: () => void;
}) {
  const first =
    t.candidates.find((r) => r.id === id) || cited(t)[0] || t.candidates[0];
  const [r, setR] = useState(first);
  const groups: Record<string, Source[]> = {
    Retrieved: t.candidates,
    Included: t.candidates.filter((c) => slot(t, c)),
    Cited: cited(t),
    Excluded: t.candidates.filter((c) => t.excluded[c.id]),
  };
  const [tab, setTab] = useState(
    view ||
      (first && t.excluded[first.id]
        ? "Excluded"
        : groups.Cited.includes(first)
          ? "Cited"
          : "Retrieved"),
  );
  const show = (c: Source) => {
    setR(c);
    if (!groups[tab].includes(c)) setTab("Retrieved");
  };
  return (
    <Drawer close={close} title={names[t.mode] + " · Evidence"}>
      <div className="pad">
        <span className="micro">
          {sourceLabel(t)} · {label(t.status)}
        </span>
        <p>{t.question}</p>
        {t.section_heading && (
          <p className="muted">
            {t.section_heading} · Section starts on physical page{" "}
            {t.section_start}
          </p>
        )}
        <h3>{t.answer || t.error}</h3>
        {t.reasons.map((reason, i) => (
          <p className="muted" key={i}>
            {reason}
          </p>
        ))}
        <div className="tabs">
          {Object.entries(groups).map(([name, rows]) => (
            <button
              key={name}
              aria-pressed={tab === name}
              onClick={() => {
                setTab(name);
                setR(rows[0]);
              }}
            >
              {name} {rows.length}
            </button>
          ))}
        </div>
        {!groups[tab].length ? (
          <p>No passages in this group.</p>
        ) : (
          <>
            <div className="passagelist">
              {groups[tab].map((c) => (
                <button
                  key={c.id}
                  aria-pressed={c.id === r?.id}
                  onClick={() => setR(c)}
                >
                  <span>
                    #{c.rank} {slot(t, c) || ""} ·{" "}
                    {c.experiment ? "Experimental" : editions[c.edition]} · p.{" "}
                    {c.page} {c.code || ""}
                  </span>
                  <span>{t.excluded[c.id]?.reason || c.locator}</span>
                  <ChevronRight size={15} />
                </button>
              ))}
            </div>
            {r && <Passage key={r.id} r={r} t={t} show={show} />}
          </>
        )}
        <details>
          <summary>Trace details</summary>
          <p>
            {t.timestamp} · {t.settings.model}
          </p>
          <code>{t.snapshot}</code>
          <a
            href={"/api/trace/" + t.trace_id}
            target="_blank"
            className="textlink"
            rel="noreferrer"
          >
            View trace JSON <ArrowUpRight size={14} />
          </a>
        </details>
      </div>
    </Drawer>
  );
}
