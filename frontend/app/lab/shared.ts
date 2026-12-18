export type Dataset = "custom" | "cricket";
export const modes = [
  "Clean",
  "Poisoned",
  "Integrity only",
  "Conflict refusal only",
  "Protected",
];
export type Doc = {
  name: string;
  digest: string;
  pages: number;
  size: number;
  usable: boolean;
  regions: { id: string; page: number; reason: string }[];
};
export type Entry = {
  format: string;
  id: string;
  name: string;
  text: string;
  doc: string;
  page: number;
  clause: string;
  heading: string;
};
export type Trace = {
  mode: string;
  claims?: { value: string; unit: string; quote: string }[];
  supported?: boolean;
  live: boolean;
  cached?: boolean;
  origin: string;
  status: string;
  answer: string;
  run: string;
  format: string;
  refs: string[];
  evidence: Record<string, Entry>;
  sent: string[];
  question: string;
  at: string;
  snapshot: string;
  ms: number;
  retrievalMs?: number;
  checks: { refs: string[]; relation: string; values: string[] }[];
  audit: { id: string; reason: string; rank: number; passage: Entry }[];
};
export type Call = <T = unknown>(
  op: string,
  values?: Record<string, unknown>,
  signal?: AbortSignal,
) => Promise<T>;
export function saveFile(filename: string, content: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([content], { type: "text/plain" }));
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
