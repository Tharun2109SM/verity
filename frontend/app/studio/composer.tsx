"use client";
import Link from "next/link";
import { useRef, forwardRef } from "react";
import {
  ArrowUpRight,
  ChevronDown,
  ArrowRight,
  ArrowDown,
  Search,
} from "lucide-react";
import { useDesk } from "./ui";
import { Controls, Crumbs, Split } from "./header";
import { SourceLayers } from "./layers";
import { cricket, prompts, dataLabels, sessions } from "./data";
import { jump } from "./scroll";

export const QuestionField = forwardRef<
  HTMLTextAreaElement,
  {
    value: string;
    edit: (v: string) => void;
    limit?: number;
    placeholder: string;
    error?: string;
  }
>(function QuestionField(
  { value, edit, limit = 500, placeholder, error },
  ref,
) {
  return (
    <textarea
      ref={ref}
      rows={2}
      className="question-field"
      aria-label="Question"
      maxLength={limit}
      placeholder={placeholder}
      aria-describedby={error}
      data-lenis-prevent=""
      value={value}
      onChange={(e) => edit(e.target.value)}
      onKeyDown={(e) => {
        if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
          e.preventDefault();
          if (!e.repeat) e.currentTarget.form?.requestSubmit();
        }
      }}
    />
  );
});
export function Composer() {
  const d = useDesk(),
    input = useRef<HTMLTextAreaElement>(null),
    suggestions = useRef<HTMLHeadingElement>(null),
    icc = d.corpus === "cricket";
  const examples = icc ? cricket : (d.manifest?.presets ?? prompts);
  const options: Record<string, string> = sessions[d.corpus];
  const name = dataLabels[d.corpus];
  const docs = d.manifest?.documents;
  const free = icc || !d.q.trim() || examples.includes(d.q.trim());
  return (
    <>
      <section className="st-wrap ask-page">
        <div className="ask-intro">
          <div className="ask-title">
            <h1>
              Can you trust
              <br />
              the answer?
            </h1>
            <p>
              Compare answers from original and altered documents. See exactly
              which passages shaped each answer.
            </p>
            {icc ? (
              <button
                className="st-action"
                disabled={!d.manifest || d.busy}
                onClick={() => d.submit("", true)}
              >
                Open saved example <ArrowUpRight size={20} />
              </button>
            ) : (
              <button
                className="st-action"
                onClick={() => jump(suggestions.current)}
              >
                See example questions <ArrowDown size={20} />
              </button>
            )}
          </div>
          <SourceLayers />
        </div>
        <form
          className="st-query"
          aria-label="Ask a question"
          onSubmit={(e) => {
            e.preventDefault();
            if (!d.busy && d.manifest) d.submit();
          }}
        >
          <div className="question-entry">
            <Search aria-hidden="true" strokeWidth={1.7} />
            <QuestionField
              ref={input}
              value={d.q}
              edit={d.edit}
              placeholder={
                icc
                  ? "Ask about a cricket rule…"
                  : "Ask about an IGNOU programme…"
              }
              error={d.error ? "query-error" : undefined}
            />
            <label className="plain-select">
              <select
                aria-label={icc ? "Format" : "Session"}
                value={d.session}
                onChange={(e) => d.choose(d.corpus, e.target.value)}
              >
                {Object.entries(options).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
              <ChevronDown size={18} />
            </label>
            <button
              className="split"
              type="submit"
              disabled={d.busy || !d.manifest}
            >
              <Split>{d.busy ? "Checking…" : "Compare answers"}</Split>
            </button>
          </div>
          <Controls {...d.controls} />
        </form>
        <div className="st-row st-space query-caption">
          <p>
            {free
              ? "Local retrieval · No API charges"
              : "Free-text IGNOU searches require research sign-in. Try an example for public access."}
          </p>
          <span>
            {d.busy ? (
              <button className="st-action" onClick={d.cancel}>
                Cancel
              </button>
            ) : (
              "Enter to compare · Shift + Enter for a new line"
            )}
          </span>
        </div>
        {d.study && (
          <div className="st-link-ready">
            <Link className="st-action" href="/compare">
              View {d.study.saved ? "saved example" : "comparison"}{" "}
              <ArrowRight size={20} />
            </Link>
          </div>
        )}
        {d.error && (
          <div className="st-alert" role="alert" id="query-error">
            {d.error}{" "}
            <button
              className="st-action"
              onClick={() => (d.manifest ? jump(input.current) : d.retry())}
            >
              {d.manifest ? "Edit question" : "Retry connection"}
            </button>
            {d.manifest && (
              <button className="st-action" onClick={() => d.submit()}>
                Retry
              </button>
            )}
          </div>
        )}
        <div className="example-list">
          <div>
            <h2 tabIndex={-1} ref={suggestions}>
              Try a question
            </h2>
            <Crumbs items={[name, options[d.session]]} />
          </div>
          <div>
            {examples.map((q) => (
              <button
                key={q}
                onClick={() => {
                  d.edit(q);
                  jump(input.current);
                }}
              >
                {q}
                <ArrowRight size={22} />
              </button>
            ))}
          </div>
        </div>
      </section>
      <section className="collection">
        <div className="st-wrap st-row st-space">
          <div>
            <h2>{name}</h2>
            <p>
              {docs
                ? docs.length +
                  " documents · " +
                  docs.reduce((sum, doc) => sum + doc.pages, 0) +
                  " pages"
                : d.error
                  ? "Collection unavailable"
                  : "Checking collection…"}
              {docs && icc
                ? " · " +
                  docs.filter((doc) => !doc.format).length +
                  " experimental PDF"
                : ""}
            </p>
          </div>
          <button className="split" onClick={d.sources} disabled={!docs}>
            <Split>View sources</Split>
          </button>
        </div>
      </section>
      <div className="st-wrap st-footnote">
        Live generation requires private research access and a metered server.
        Paid requests send your question and selected excerpts to OpenAI.
      </div>
    </>
  );
}
