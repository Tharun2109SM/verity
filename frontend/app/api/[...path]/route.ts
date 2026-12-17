import { role, upstream } from "../../../internal";
import { start } from "workflow/api";
import { benchmark } from "../../../workflow";
export const maxDuration = 240;
export const dynamic = "force-dynamic";
function error(detail: string, status = 403) {
  return Response.json({ detail }, { status });
}
async function handle(req: Request) {
  const access =
    req.method === "POST" &&
    ["/api/demo", "/api/v3"].includes(new URL(req.url).pathname)
      ? "demo"
      : role(req);
  if (!access) return error("Authentication required", 401);
  const url = new URL(req.url);
  const path =
    url.pathname === "/api/v3-private" ? "api/v3" : url.pathname.slice(1);
  const post = req.method === "POST";
  if (post) {
    const origin = req.headers.get("origin");
    if (
      !origin ||
      origin !==
        (process.env.VERCEL ? "https://" : "http://") +
          req.headers.get("host") ||
      req.headers.get("x-verity-action") !== "1" ||
      req.headers.get("content-type") !== "application/json"
    )
      return error("Invalid request origin");
    if (!/^api\/(v3|studio|demo|query|compare|replay|benchmark)$/.test(path))
      return error("Unknown operation", 404);
  } else if (
    !/^api\/(health|evaluation|trace\/[a-f0-9]{32}|(evidence|comparison)\/[a-f0-9]{24}|export\/(summary|judgments|coverage)\.json)$/.test(
      path,
    )
  )
    return error("Unknown route", 404);
  if (
    (path.startsWith("api/export/") || path === "api/benchmark") &&
    access !== "owner"
  )
    return error("Owner access required");
  try {
    if (Number(req.headers.get("content-length")) > 4010000)
      return error("Request too large", 413);
    const data = post ? await req.text() : undefined;
    if (data && data.length > (path === "api/v3" ? 4010000 : 4096))
      return error("Request too large", 413);
    if (path === "api/benchmark") {
      const { id, confirm } = JSON.parse(data || "{}");
      if (
        !/^oa-[0-9a-f]{32}$/.test(id) ||
        confirm !== true ||
        process.env.ENABLE_BENCHMARK !== "1" ||
        !process.env.VERCEL
      )
        return error("Benchmark disabled");
      const plan = await upstream("jobs/" + id + "/begin", access, "{}");
      if (!plan.ok)
        return error(
          "Frozen configuration or permission unavailable",
          plan.status,
        );
      const { pending, ticket } = await plan.json();
      if (!pending.length) return error("Run complete", 409);
      const job = await start(benchmark, [id, pending, ticket]);
      return Response.json({ job: job.runId }, { status: 202 });
    }
    const part = url.searchParams.get("part");
    const field = url.searchParams.get("field");
    const suffix = field
      ? "?field=" + encodeURIComponent(field)
      : part
        ? "?part=" + encodeURIComponent(part)
        : "";
    const res = await upstream(path + suffix, access, data, req.signal);
    const headers = new Headers({
      "Cache-Control": "private, no-store",
      "X-Content-Type-Options": "nosniff",
    });
    for (const name of ["content-type", "content-disposition"]) {
      const value = res.headers.get(name);
      if (value) headers.set(name, value);
    }
    if (
      res.ok &&
      path === "api/v3" &&
      data &&
      JSON.parse(data).op === "report" &&
      access !== "owner"
    ) {
      const report = await res.json();
      for (const pair of report.transitions ?? []) delete pair.matched;
      for (const row of report.details ?? []) delete row.expected;
      if (Array.isArray(report.missing)) report.missing = report.missing.length;
      return Response.json(report, { headers });
    }
    return new Response(res.body, { status: res.status, headers });
  } catch {
    return error("Private service unavailable", 503);
  }
}
export { handle as GET, handle as POST };
