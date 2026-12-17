import { timingSafeEqual } from "node:crypto";
export function role(request: Request) {
  const auth = request.headers.get("authorization");
  if (!auth?.startsWith("Basic ")) return null;
  const user = Buffer.from(auth.slice(6), "base64");
  for (const [name, key] of [
    ["owner", process.env.OWNER_ACCESS],
    ["research", process.env.RESEARCH_ACCESS],
  ] as const) {
    if (!key || key.length < 32) continue;
    const expected = Buffer.from(name + ":" + key);
    if (expected.length === user.length && timingSafeEqual(expected, user))
      return name;
  }
  return null;
}
export function upstream(
  path: string,
  role: string,
  body?: string,
  clientSignal?: AbortSignal,
) {
  const url = process.env.BACKEND_URL,
    secret = process.env.INTERNAL_SECRET;
  if (!url || !secret || secret.length < 32)
    throw Error("Missing private binding");
  const dest = new URL(path, url);
  if (
    process.env.VERCEL &&
    ["localhost", "127.0.0.1", "[::1]"].includes(dest.hostname)
  )
    throw Error("Invalid binding");
  return fetch(dest, {
    method: body === undefined ? "GET" : "POST",
    body,
    headers: {
      "Content-Type": "application/json",
      Authorization: "Bearer " + secret,
      "x-verity-role": role,
    },
    signal: clientSignal
      ? AbortSignal.any([clientSignal, AbortSignal.timeout(225000)])
      : AbortSignal.timeout(225000),
    cache: "no-store",
    redirect: "error",
  });
}
