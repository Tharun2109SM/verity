"use client";
import { createContext, useContext, useRef, type ReactNode } from "react";
import {
  ArrowUpRight,
  Check,
  Copy,
  FileText,
  FolderOpen,
  RotateCw,
} from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { approved } from "./data";
import type { Context, Corpus, Manifest, Panel, Source, Study } from "./data";
export type Desk = {
  corpus: Corpus;
  session: string;
  choose: (c: Corpus, s: string) => void;
  manifest?: Manifest;
  q: string;
  edit: (s: string) => void;
  busy: boolean;
  cancel: () => void;
  error: string;
  submit: (v?: string, saved?: boolean) => void;
  sources: () => void;
  controls: {
    a: boolean;
    b: boolean;
    five: boolean;
    setA: (v: boolean) => void;
    setB: (v: boolean) => void;
    setFive: (v: boolean) => void;
  };
  selected?: { panel: Panel; source: Source };
  select: (panel: Panel, source?: Source) => void;
  visible: Panel[];
  study?: Study;
  format: string;
  focusFormat: (f: string) => void;
  notify: (msg: string) => void;
  preview: (c: Context, s: Source, t?: Panel, full?: boolean) => void;
  current?: Panel;
  panels: Panel[];
  reset: () => void;
  retry: () => void;
};
export const DeskContext = createContext<Desk | null>(null);
export function useDesk() {
  const d = useContext(DeskContext);
  if (!d) throw Error("Missing workspace");
  return d;
}
export function Label({
  children,
  tone = "ink",
}: {
  children: ReactNode;
  tone?: "ink" | "green" | "gold" | "alert";
}) {
  return (
    <span className="st-tag" data-tone={tone}>
      {children}
    </span>
  );
}
export function Loading({ children }: { children: ReactNode }) {
  return (
    <div className="st-loading" role="status">
      <span className="st-tech">
        <RotateCw size={14} />
        {children}
      </span>
      <i />
      <i />
    </div>
  );
}
export function Empty({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="st-box st-stack">
      <FolderOpen size={29} />
      <h2>{title}</h2>
      {children}
    </div>
  );
}
export function Hash({
  value,
  title = "SHA-256",
}: {
  value: string;
  title?: string;
}) {
  const { notify } = useDesk();
  if (!value) return <span className="st-tech">Hash unavailable</span>;
  return (
    <button
      type="button"
      className="st-hash st-tip"
      aria-label={
        "Copy " + title + " " + value.slice(0, 9) + "…" + value.slice(-6)
      }
      data-tip={value}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(value);
          notify(title + " copied");
        } catch {
          notify("Clipboard unavailable. Select the hash manually.");
        }
      }}
    >
      {title} {value.slice(0, 9)}…{value.slice(-6)} <Copy size={13} />
    </button>
  );
}
export function Citation({
  ctx,
  source: t,
  panel,
}: {
  ctx: Context;
  source: Source;
  panel?: Panel;
}) {
  const { preview } = useDesk();
  const name = t.name
    .replace(/\.pdf$/i, "")
    .replace("ICC-", "ICC ")
    .replace("-Oct2026-Extract", " · October 2026")
    .replace("Common-Prospectus-English(January2025)", "IGNOU · January 2025")
    .replace("Common-Prospectus-January-2026", "IGNOU · January 2026")
    .replace(/^Common-Prospectus$/, "IGNOU · July 2025");
  const outside = !approved(t, ctx.manifest);
  return (
    <button
      className="st-citation"
      data-outside={outside}
      onClick={() => preview(ctx, t, panel)}
    >
      <FileText size={18} />
      <span>
        {name}
        <small className="st-tech">
          {outside ? "Outside allow-list · " : ""}
          {t.page ? "PDF p. " + t.page : "Page restricted"}
          {t.clause &&
            " · " + (ctx.corpus === "cricket" ? "§ " : "") + t.clause}
        </small>
      </span>
      <ArrowUpRight size={16} />
    </button>
  );
}
export function Accordion({
  summary,
  children,
  initial = false,
}: {
  summary: ReactNode;
  children: ReactNode;
  initial?: boolean;
}) {
  const reduce = useReducedMotion(),
    holder = useRef<HTMLDivElement>(null);
  return (
    <details
      className="st-fold"
      open={initial}
      onToggle={(e) => {
        if (!reduce && e.currentTarget.open)
          holder.current?.animate(
            [
              { opacity: 0.15, transform: "translateY(-4px)" },
              { opacity: 1, transform: "none" },
            ],
            { duration: 210 },
          );
      }}
    >
      <summary>{summary}</summary>
      <div ref={holder} className="st-fold-content">
        {children}
      </div>
    </details>
  );
}
export function Toast({ text }: { text: string }) {
  return (
    <motion.div
      className="st-toast st-row"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      role="status"
    >
      <Check size={15} />
      {text}
    </motion.div>
  );
}
