export const modes = ["clean", "poisoned", "protected"] as const;
export const names = {
  clean: "Clean",
  poisoned: "Mixed",
  protected: "Protected",
  integrity_only: "Integrity only",
  applicability_only: "Applicability only",
};
export type Mode = keyof typeof names;
export const editions: Record<string, string> = {
  "2025-01": "January 2025",
  "2025-07": "July 2025",
  "2026-01": "January 2026",
};
export type Change = { op: string; left: string; right: string };
export type Source = {
  id: string;
  raw: string;
  experiment: boolean;
  page: number;
  printed?: number;
  footer?: string;
  anomaly?: boolean;
  locator: string;
  edition: string;
  filename: string;
  rank: number;
  section: string;
  code?: string;
  score: number;
  fields?: Record<string, string>;
  note?: { page: number; text: string };
  continuation?: { page: number };
  comparison?: string;
  related?: string;
  scopeNote?: string;
  redacted?: boolean;
  changes: Change[];
  ocr?: boolean;
};
export type Trace = {
  trace_id: string;
  mode: Mode;
  question: string;
  answer: string;
  status: string;
  preview: boolean;
  settings: { model: string };
  error?: string;
  timing: { total_ms: number };
  refs: string[];
  included: Record<string, string>;
  candidates: Source[];
  excluded: Record<string, { check: string; reason: string }>;
  refills: string[];
  calls: { attempted: boolean }[];
  section_start?: number;
  section_heading?: string;
  component?: string;
  edition?: string;
  reasons: string[];
  snapshot: string;
  timestamp: string;
  programme?: string;
  topic?: string;
  scored: boolean;
  intervention?: { answer: boolean; passages: string[] };
};
export type Judgment = {
  qid: string;
  trace_id: string;
  question: string;
  mode: Mode;

  answer: string;
  outcome: string;
  status: string;
  unsupported: boolean;
  source: string;

  flags: string[];
  top5: boolean;
  reached: boolean;
  cited: boolean;
};
type Counts = {
  correct: number;
  wrong: number;
  withheld: number;
  refused: number;
  conflict: number;
  blocked: number;
  citation_failure: number;
  clarify: number;
  error: number;
};
type Metrics = {
  retrieved: number;
  included: number;
  sent: number;
  target: Counts;
  control: Counts;
  wrong: number;
  median_ms: number;
  unsupported: number;
  top5: number;
  reached: number;
  cited: number;
  excluded_references: number;
  applicable: number;
};
export type Evaluation = {
  run: {
    completed: number;
    total: number;
    missing: number;
    frozen: string;
    enabled: boolean;
    owner: boolean;
    errors: number;
    claimed: number;
    estimated_max: number;
    id: string;
    config?: {
      model: {
        model: string;
        prompt: string;
        options: { max_output_tokens: number };
      };
      snapshot: string;
    };
  };
  judgments: Judgment[];
  summary?: {
    modes: Record<Mode, Metrics>;
    review_pending: number;
    provider_calls: number;
    transitions: number;
    recovered: number;
    refused: number;
  };
};
export type Health = {
  live: boolean;
  cleanLive: boolean;
  model: { provider: string; model: string };
  trust?: string;
  counts: { clean: number; mixed: number };
  report: {
    snapshot: string;
    documents: Record<
      string,
      {
        filename: string;
        edition: string;
        physical_pages: number;
        sha256: string;
        extracted: number;
        image_only: number;
        ocr: number;
      }
    >;
  };
};
export type Open = (t: Trace, id?: string, view?: string) => void;
export const slot = (t: Trace, r: Source) =>
  Object.keys(t.included).find((k) => t.included[k] === r.id);
export const cited = (t: Trace) =>
  t.refs
    .map((k) => t.candidates.find((r) => r.id === t.included[k]))
    .filter((x): x is Source => !!x);
export const label = (s: string) => s.replaceAll("_", " ");
export async function api<T>(
  path: string,
  data?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const res = await fetch(
    "/api/" + path,
    data
      ? {
          signal,
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Verity-Action": "1",
          },
          body: JSON.stringify(data),
        }
      : { signal, cache: "no-store" },
  );
  if (!res.ok) {
    const d = await res.json().catch(() => ({}));
    throw Error(
      typeof d.detail === "string"
        ? d.detail
        : "Request failed (" + res.status + "). Check workspace access.",
    );
  }
  return res.json();
}

export function sourceLabel(t: Trace) {
  if (t.scored) return "Saved example";
  if (t.preview) return "Retrieval only";
  if (t.calls.some((c) => c.attempted))
    return t.error ? "OpenAI error" : "Live OpenAI";
  return t.error ? "Request failed" : "Evidence check";
}
