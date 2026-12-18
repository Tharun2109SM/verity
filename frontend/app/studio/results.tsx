"use client";
import type { ReactNode } from "react";
import Link from "next/link";
import { ArrowRight, ArrowUpRight, FileText } from "lucide-react";
import { diffWordsWithSpace, diffSentences } from "diff";
import {
  approved,
  outside,
  status,
  dataLabels,
  sessions,
  type Panel,
  type Source,
} from "./data";
import { useDesk } from "./ui";
import { Controls, Crumbs, Split } from "./header";
import { SourceWarning } from "../studio/source-warning";
import { jump } from "./scroll";
// Do not turn identifiers like T20I or QPNM2 into measured changes.
const numericValue = /(?<![\p{L}\d.])(\d+(?:[.,]\d+)*%?)(?![\p{L}\d]|\.\d)/gu;
export function Changes({
  before,
  after,
  side = "both",
  level = "word",
}: {
  before: string;
  after: string;
  side?: "left" | "right" | "both";
  level?: "word" | "sentence" | "number";
}) {
  const parts =
    level === "sentence"
      ? diffSentences(before, after)
      : diffWordsWithSpace(before, after);
  return (
    <>
      {parts.map((p, i) => {
        if (!p.added && !p.removed) return p.value;
        if ((p.added && side === "left") || (p.removed && side === "right"))
          return null;
        if (level === "number") {
          return p.value
            .split(numericValue)
            .map((token, j) =>
              j % 2 ? (
                p.removed ? (
                  <del key={i + "-" + j}>{token}</del>
                ) : (
                  <ins key={i + "-" + j}>{token}</ins>
                )
              ) : (
                token
              ),
            );
        }
        return p.removed ? (
          <del key={i}>{p.value}</del>
        ) : (
          <ins key={i}>{p.value}</ins>
        );
      })}
    </>
  );
}
export function FormatPicker() {
  const { study, format, focusFormat } = useDesk();
  const formats = Array.from(new Set(study?.results.map((t) => t.format)));
  return formats.length < 2 ? null : (
    <div className="st-row">
      {formats.map((f) => (
        <button
          key={f}
          aria-pressed={format === f}
          className={"st-btn" + (format !== f ? " light" : "")}
          onClick={() => focusFormat(f)}
        >
          {f}
        </button>
      ))}
    </div>
  );
}
export function NoRun({ title }: { title: string }) {
  const d = useDesk();
  return (
    <section className="st-wrap st-page st-stack">
      <Crumbs items={[dataLabels[d.corpus], "No comparison selected"]} />
      <h1>{title}</h1>
      <p>
        Ask a question to compare sources and inspect the passages behind each
        result. Refreshing clears this tab’s comparison.
      </p>
      <div className="st-row">
        <Link href="/" className="split">
          <Split>Ask a question</Split>
        </Link>
        {d.corpus === "cricket" && (
          <button
            className="st-action"
            disabled={d.busy || !d.manifest}
            onClick={() => d.submit("", true)}
          >
            Open saved example <ArrowUpRight />
          </button>
        )}
      </div>
      {d.error && (
        <p role="alert">
          {d.error}{" "}
          <button
            className="st-action"
            onClick={() => (d.manifest ? d.submit("", true) : d.retry())}
          >
            Retry
          </button>
        </p>
      )}
    </section>
  );
}

// Only project a simple measured value if the comparison engine tied it to
// this exact passage. Unmatched, qualified and compound answers stay verbatim.
function measurement(panel: Panel, panels: Panel[]) {
  if (
    panel.status !== "excerpt" ||
    panel.refs.length !== 1 ||
    !/\bhow many\b/i.test(panel.question)
  )
    return;
  const source = panel.evidence[panel.refs[0]];
  if (
    !source ||
    source.text !== panel.answer ||
    !source.clause ||
    !source.format ||
    /[;,\n].*[;,]|\b(if|unless|except|provided|but|or|and|when|where|reduced|between|each of|however|rescheduled)\b|[.!?]\s+\S/i.test(
      source.text,
    )
  )
    return;
  const values = new Set<string>();
  for (const t of panels) {
    if (
      t.format !== panel.format ||
      t.snapshot !== panel.snapshot ||
      t.question !== panel.question
    )
      continue;
    for (const check of t.checks) {
      if (
        check.relation !== "contradiction" ||
        check.refs.length !== check.values.length
      )
        continue;
      check.refs.forEach((ref, i) => {
        const r = t.evidence[ref];
        if (
          r?.id === source.id &&
          r.doc === source.doc &&
          r.text === source.text &&
          r.clause === source.clause
        )
          values.add(check.values[i]);
      });
    }
  }
  if (values.size !== 1) return;
  const match =
    /^(\d+(?:\.\d+)?) (over|run|ball|player|minute|wicket|day|hour|fielder)$/.exec(
      [...values][0],
    );
  if (!match) return;
  const [, value, unit] = match;
  if (
    value.length > 3 ||
    /\d\s*(?:to|[-–—])\s*\d|\b(?:minimum|maximum) of \d+.+\d+|\b(?:otherwise|depending|until|during|only if|subject to|instead)\b/i.test(
      source.text,
    )
  )
    return;
  if (
    !new RegExp("\\bhow many " + unit + "s\\b", "i").test(panel.question) ||
    /\b(if|or|and|when|except|reduced|rescheduled)\b/i.test(panel.question)
  )
    return;
  const mentions = Array.from(
    source.text.matchAll(
      new RegExp("\\b(\\d+(?:\\.\\d+)?)\\)?\\s+" + unit + "s?\\b", "gi"),
    ),
  );
  if (mentions.length !== 1 || mentions[0][1] !== value) return;
  return { value, unit: unit + (Number(value) === 1 ? "" : "s") };
}
export function ResultPanel({
  mode,
  conflict,
  detail,
  children,
}: {
  mode: string;
  conflict: boolean;
  detail: ReactNode;
  children: ReactNode;
}) {
  return (
    <article
      className={"mode-panel" + (conflict ? " conflicting" : "")}
      data-mode={mode}
    >
      <div className="panel-label">
        <h2>{mode}</h2>
        {detail}
      </div>
      {children}
    </article>
  );
}
export function ModePanel({ t }: { t: Panel }) {
  const d = useDesk(),
    ctx = d.study!.params;
  const p = t.evidence[t.refs[0]];
  const isICC = ctx.corpus === "cricket";
  const value = isICC ? measurement(t, d.panels) : undefined;
  const selected = d.selected?.panel.run === t.run;
  const file = (s: Source) =>
    isICC
      ? approved(s, ctx.manifest)
        ? "ICC " + s.format
        : "Experimental PDF"
      : s.name;
  const altIn = Object.values(t.evidence).some(
    (s) => !approved(s, ctx.manifest),
  );
  const altOut = t.audit.some(outside);
  const note =
    t.status === "conflict"
      ? "Sources disagree"
      : t.status !== "excerpt"
        ? status(t)
        : altIn
          ? isICC
            ? "Altered passage included"
            : "Unapproved passage included"
          : altOut
            ? isICC
              ? "Altered passage excluded"
              : "Unapproved passage excluded"
            : Object.keys(t.evidence).length
              ? "Verified sources only"
              : "No supporting source";
  return (
    <ResultPanel
      mode={t.mode}
      conflict={t.status === "conflict"}
      detail={
        <Link
          aria-label={"Inspect " + t.mode}
          prefetch={false}
          href={"/evidence/" + t.run}
          onClick={() => d.select(t, selected ? d.selected?.source : p)}
        >
          <ArrowUpRight size={29} />
        </Link>
      }
    >
      {value ? (
        <div className="measure" role="group" aria-label={t.answer}>
          <span>{value.value}</span> <span>{value.unit}</span>
        </div>
      ) : (
        <div className="answer-prose" data-long={t.answer.length > 115}>
          {t.status === "conflict" && <strong>Sources disagree</strong>}
          <p>{t.answer || status(t)}</p>
          {t.status === "conflict" &&
            t.refs.map((ref) => (
              <p className="claim" key={ref}>
                {file(t.evidence[ref])} ·{" "}
                {t.evidence[ref].text || "Text restricted"}
              </p>
            ))}
        </div>
      )}
      {t.status !== "conflict" && <p className="panel-note">{note}</p>}
      <div className="panel-sources">
        {t.refs.length ? (
          t.refs.map((ref) => {
            const s = t.evidence[ref];
            return (
              <button
                key={ref}
                aria-label={
                  file(s) +
                  (s.page ? " · p. " + s.page : " · Page restricted") +
                  " · " +
                  t.mode +
                  " citation · " +
                  s.name
                }
                aria-pressed={selected && d.selected?.source.id === s.id}
                onClick={() => {
                  d.select(t, s);
                  requestAnimationFrame(() =>
                    jump(document.getElementById("source-strip")),
                  );
                }}
              >
                <FileText size={17} />
                <span>
                  {file(s)}
                  {s.page ? " · p. " + s.page : " · Page restricted"}
                </span>
                <ArrowRight size={21} />
              </button>
            );
          })
        ) : (
          <span>No citation returned</span>
        )}
      </div>
    </ResultPanel>
  );
}
export function Strip({
  source: s,
  documentName,
  open,
}: {
  source: Source;
  documentName: string;
  open: () => void;
}) {
  const section = s.clause?.split(".").slice(0, -1).join(".");
  return (
    <section
      id="source-strip"
      tabIndex={-1}
      className="source-strip"
      aria-label="Source inspector"
    >
      <div>
        <h2>Source inspector</h2>
        <div key={s.doc}>
          <p>{documentName}</p>
          <span>
            {[
              s.page ? "Page " + s.page : "Page restricted",
              s.clause && "Clause " + s.clause,
            ]
              .filter(Boolean)
              .join(" · ")}
          </span>
        </div>
      </div>
      <div key={s.id} className="source-paper">
        <small>Extracted passage</small>
        {s.heading && (
          <b>
            <span>{section}</span>
            {s.heading.split(" · ").at(-1)}
          </b>
        )}
        <div>
          <span>{s.clause}</span>
          {s.text ? <mark>{s.text}</mark> : "Excerpt restricted"}
        </div>
      </div>
      <button
        onClick={open}
        aria-label={
          "Open source · " + s.name + (s.page ? " · page " + s.page : "")
        }
      >
        <ArrowUpRight size={34} />
      </button>
    </section>
  );
}
export function Board() {
  const d = useDesk(),
    { params: ctx, saved } = d.study!;
  const s = d.selected?.source;
  const format = d.format;
  const doc = ctx.manifest.documents.find((doc) => doc.format === format);
  const icc = ctx.corpus === "cricket";
  const title = icc && format ? "ICC Men’s " + format : dataLabels[ctx.corpus];
  const edition = icc
    ? doc?.edition
    : sessions.ignou[ctx.session as keyof typeof sessions.ignou];
  return (
    <>
      <div className="st-wrap comparison">
        <Crumbs
          items={[
            title,
            edition,
            s?.clause && "Clause " + s.clause,
            saved && "Saved example",
          ]}
        />
        <FormatPicker />
        <div className="question-row">
          <h1>{ctx.q}</h1>
          <Link href="/" className="split">
            <Split>Ask another</Split>
          </Link>
        </div>
        <Controls {...d.controls} />
        {d.visible.length === 2 && (
          <p className="baseline-note">
            Both defences are off. Poisoned is the mixed-source baseline.
          </p>
        )}
        {d.controls.five && (
          <p className="baseline-note">
            Showing all configurations. Switches select the defence for
            Three-way view.
          </p>
        )}
        <SourceWarning
          panels={d.visible}
          open={(t, ref) => d.preview(ctx, t.evidence[ref], t)}
        />
        <div className="st-board" data-count={d.visible.length}>
          {d.visible.map((t) => (
            <ModePanel key={t.run} t={t} />
          ))}
        </div>
      </div>
      {s ? (
        <Strip
          source={s}
          documentName={
            icc && approved(s, ctx.manifest)
              ? "ICC Men’s " + s.format + " Playing Conditions"
              : s.name
          }
          open={() => d.preview(ctx, s, d.selected?.panel)}
        />
      ) : (
        <div className="source-strip">
          <div>
            <h2>Source inspector</h2>
            <p>
              No cited passage to preview. Open a result to review retrieval.
            </p>
          </div>
        </div>
      )}
      <div className="st-wrap st-footnote">
        {saved ? "Saved retrieval example" : "Local retrieval"} · No AI
        generation.{" "}
        {icc
          ? "The experimental PDF contains deliberately altered passages. "
          : ""}
        <button className="st-action" onClick={d.sources}>
          View sources <ArrowUpRight size={18} />
        </button>
      </div>
    </>
  );
}
