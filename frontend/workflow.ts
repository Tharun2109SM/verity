import { sleep } from "workflow";
import { upstream } from "./internal";
async function checkpoint(id: string, n: number, ticket: string) {
  "use step";
  const res = await upstream(
    "jobs/" + id + "/" + n,
    "owner",
    JSON.stringify({ ticket }),
  );
  if (!res.ok) throw Error("Checkpoint failed (" + res.status + ")");
  return (await res.json()).state as string;
}
export async function benchmark(id: string, pending: number[], ticket: string) {
  "use workflow";
  // One pair at a time. At most two calls per pair including support repair.
  for (const n of pending) {
    await checkpoint(id, n, ticket);
    await sleep("13s");
  }
}
