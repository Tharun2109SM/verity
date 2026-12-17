import { modes } from "../lab/shared";
import type { Entry, Trace } from "../lab/shared";
export type Corpus = "ignou" | "cricket";
export type Source = Omit<Entry, "page" | "format" | "heading"> & {
  page: number | null;
  approved?: boolean;
  edition?: string;
  boxes?: number[][];
  format?: string;
  heading?: string;
};
export type Candidate = {
  id: string;
  rank: number | null;
  reason: string;
  score?: number;
  check?: string;
  passage: Source;
};
export type Panel = Omit<Trace, "audit" | "evidence" | "sent" | "ms"> & {
  audit: Candidate[];
  evidence: Record<string, Source>;
  policy: [boolean, boolean];
  retrievalMs?: number;
  ms?: number;
};
export type Manifest = {
  snapshot: string;
  token?: string;
  presets?: string[];
  verified?: boolean;
  documents: {
    name?: string;
    edition?: string;
    pages: number;
    digest?: string;
    format?: string;
  }[];
};
export type Context = {
  corpus: Corpus;
  session: string;
  q: string;
  choice?: number;
  manifest: Manifest;
};
export type Study = { saved?: boolean; params: Context; results: Panel[] };
export type Repeat = {
  state: string;
  control?: { answer: string; status: string };
  variant?: { answer: string; status: string };
  omitted: string[];
  gateOnly?: boolean;
};
export type Saved = Pick<
  Panel,
  | "mode"
  | "question"
  | "status"
  | "answer"
  | "run"
  | "ms"
  | "refs"
  | "evidence"
  | "origin"
> & { outcome: string; expected?: string };
export type Pair = {
  matched?: { qid: string; group: string }[];
  pair: string;
  change: string;
  reductionPP: number;
  targetChanges: { correct: number; abstain: number };
  targetAbstentions: number;
};
export type Report = {
  count: number;
  calls: number;
  complete?: boolean;
  pending?: boolean;
  at: string;
  model: string;
  plan: string;
  snapshot: string;
  details: Saved[];
  rows: Record<string, Record<string, string>>;
  transitions: Pair[];
};
export const sessions = {
  ignou: {
    "2026-01": "Jan 2026",
    "2025-07": "Jul 2025",
    "2025-01": "Jan 2025",
    All: "All editions",
  },
  cricket: { All: "All formats", T20I: "T20I", ODI: "ODI", Test: "Test" },
};
export const cricket = [
  "How many overs are in the opening Powerplay of a full 20-over T20I innings?",
  "In a full 20-over T20I innings, how many overs can one bowler bowl at most?",
  "If a T20I innings is rescheduled to eight overs, what is the maximum one bowler may bowl?",
];
export const prompts = [
  "What is the practical attendance requirement for Nurse Manager (QPNM)?",
  "What is the semester fee for the Master of Business Administration (MBA) programme?",
  "What is the credit transfer policy under the Academic Bank of Credits?",
];
export const questionLabels = {
  ignou: ["Attendance rule", "MBA fee", "Credit transfer"],
  cricket: ["Powerplay", "Bowling limit", "Short innings"],
};
export const dataLabels = {
  ignou: "IGNOU · 3 editions",
  cricket: "ICC Cricket",
};
export function issue(e: unknown) {
  return e instanceof Error
    ? e.name === "TimeoutError"
      ? "The service took too long. Try again."
      : e.name === "AbortError"
        ? "Request cancelled."
        : e.message
    : "Could not complete the request.";
}
function request(
  path: string,
  body: undefined,
  signal: AbortSignal,
  blob: true,
): Promise<Blob>;
function request<T>(
  path: string,
  body?: object,
  signal?: AbortSignal,
): Promise<T>;
async function request(
  path: string,
  body?: object,
  signal?: AbortSignal,
  blob?: boolean,
): Promise<unknown> {
  const timeout = AbortSignal.timeout(35000);
  let r: Response;
  try {
    r = await fetch("/api/" + path, {
      method: body ? "POST" : "GET",
      headers: body
        ? { "Content-Type": "application/json", "X-Verity-Action": "1" }
        : {},
      body: body ? JSON.stringify(body) : undefined,
      signal: signal ? AbortSignal.any([timeout, signal]) : timeout,
      cache: "no-store",
    });
  } catch (e) {
    if (e instanceof TypeError)
      throw Error("Network unavailable. Check your connection to VERITY.");
    throw e;
  }
  if (!r.ok) {
    const detail = await r.json().catch(() => null);
    throw Error(
      r.status === 401
        ? "Research access required. Sign in with your research account, use a suggested question or choose ICC Cricket."
        : r.status === 429
          ? "Request limit reached. Please wait a minute before retrying."
          : r.status === 410
            ? "The session expired. Refresh to open a new workspace."
            : typeof detail?.detail === "string"
              ? detail.detail
              : "Service error (" + r.status + "). Try again.",
    );
  }
  return blob ? r.blob() : r.json();
}
export const openSource = (corpus: Corpus, signal: AbortSignal) =>
  corpus === "ignou"
    ? request<Manifest>("demo", { action: "summary" }, signal)
    : request<Manifest>("v3", { dataset: "cricket", op: "open" }, signal);
function envelope(manifest: Manifest) {
  return {
    dataset: "cricket",
    snapshot: manifest.snapshot,
    token: manifest.token,
  };
}
function prospectus<T>(
  ctx: Context,
  action: string,
  extra: object,
  signal: AbortSignal,
) {
  const preset = ctx.choice !== undefined;
  return request<T>(
    preset ? "demo" : "studio",
    {
      action,
      edition: ctx.session === "All" ? null : ctx.session,
      ...(preset ? { choice: ctx.choice } : { question: ctx.q }),
      ...extra,
    },
    signal,
  );
}
const modeId = (name: string) =>
  ["clean", "poisoned", "integrity_only", "applicability_only", "protected"][
    modes.indexOf(name)
  ];
export async function compare(
  ctx: Context,
  signal: AbortSignal,
  saved = false,
) {
  type Output = { results?: Panel[]; clarify?: string };
  const response =
    ctx.corpus === "ignou"
      ? await prospectus<Output>(ctx, "studio", { five: true }, signal)
      : await request<Output>(
          "v3",
          {
            ...envelope(ctx.manifest),
            ...(saved
              ? { op: "saved" }
              : {
                  op: "compare",
                  live: false,
                  question: ctx.q,
                  format: ctx.session,
                  modes,
                }),
          },
          signal,
        );
  if (response.clarify)
    throw Error("Clarification needed · " + response.clarify);
  const rr = response.results;
  const order = modes;
  const policies = ["00", "00", "10", "01", "11"];
  if (
    !rr?.length ||
    rr.length % order.length !== 0 ||
    new Set(rr.map((t) => t.run)).size !== rr.length ||
    new Set(rr.map((t) => t.format)).size !== rr.length / order.length ||
    rr.some(
      (t, i) =>
        !t?.run ||
        t.mode !== order[i % order.length] ||
        t.format !== rr[i - (i % order.length)].format ||
        !Array.isArray(t.audit) ||
        !Array.isArray(t.checks) ||
        !Array.isArray(t.policy) ||
        t.policy.map(Number).join("") !== policies[i % order.length] ||
        !t.refs?.every((k) => t.evidence[k]) ||
        t.snapshot !== ctx.manifest.snapshot ||
        t.live !== false,
    )
  )
    throw Error(
      "Incomplete or mismatched evidence. Refresh to check the source snapshot.",
    );
  return rr;
}
export async function view(
  ctx: Context,
  p: Source,
  t: Panel | undefined,
  signal: AbortSignal,
) {
  if (ctx.corpus === "cricket" && p.page) {
    const data = await request<{ image: string }>(
      "v3",
      {
        ...envelope(ctx.manifest),
        op: "preview",
        doc: p.doc,
        passage: p.id,
        page: p.page,
      },
      signal,
    );
    return "data:image/png;base64," + data.image;
  }
  const slot = t?.refs.find((k) => t.evidence[k]?.id === p.id);
  if (ctx.choice !== undefined && t && slot && p.approved) {
    const data = await prospectus<{ image: string }>(
      ctx,
      "page",
      { mode: modeId(t.mode), slot, run: t.run },
      signal,
    );
    return "data:image/png;base64," + data.image;
  }
  if (!/^[0-9a-f]{24}$/.test(p.id)) throw Error("This source is unavailable.");
  const png = await request("evidence/" + p.id, undefined, signal, true);
  if (png.type !== "image/png") throw Error("Unexpected page format.");
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(Error("Could not read the original page."));
    reader.readAsDataURL(png);
  });
}
export function replay(
  ctx: Context,
  t: Panel,
  slot: string,
  signal: AbortSignal,
) {
  return ctx.corpus === "ignou"
    ? prospectus<Repeat>(
        ctx,
        "omit",
        { mode: modeId(t.mode), slot, run: t.run },
        signal,
      )
    : request<Repeat>(
        "v3",
        {
          ...envelope(ctx.manifest),
          op: "replay",
          run: t.run,
          slot,
          live: false,
        },
        signal,
      );
}
export async function loadReport(signal: AbortSignal, owner = false) {
  const path = owner ? "v3-private" : "v3";
  const manifest = await request<Manifest>(
    path,
    { dataset: "cricket", op: "open" },
    signal,
  );
  const report = await request<Report>(
    path,
    { ...envelope(manifest), op: "report" },
    signal,
  );
  if (
    report.complete &&
    (report.snapshot !== manifest.snapshot || report.details?.length !== 150)
  )
    throw Error("Saved results do not match this collection.");
  if (owner && report.complete && !report.transitions[0]?.matched)
    throw Error("This account does not have owner access.");
  return { report, manifest };
}
export function status(t: Panel) {
  if (t.status === "conflict") return "Conflict";
  if (t.status === "error") return "Service error";
  if (t.status === "restricted") return "Private evidence";
  if (t.status === "insufficient_evidence") return "Insufficient evidence";
  if (t.status === "clarify") return "Clarification needed";
  if (t.status === "excerpt") return "Retrieved excerpt";
  return t.status.replaceAll("_", " ");
}
export const outside = (c: Candidate) =>
  c.reason === "Outside the allow-list" || c.check === "A";
export const rejected = (c: Candidate) => outside(c) || !!c.check;
export function approved(p: Source, m: Manifest) {
  return (
    p.approved ?? m.documents.some((d) => !!d.format && d.digest === p.doc)
  );
}
