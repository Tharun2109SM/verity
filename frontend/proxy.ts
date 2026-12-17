import { NextRequest, NextResponse } from "next/server";
import { role } from "./internal";
export function proxy(req: NextRequest) {
  if (
    [
      "/",
      "/compare",
      "/evaluation",
      "/lab",
      "/api/v3",
      "/api/demo",
      "/icon.svg",
      "/robots.txt",
    ].includes(req.nextUrl.pathname) ||
    /^\/evidence\/(?:current|[a-f0-9]{32})$/.test(req.nextUrl.pathname)
  )
    return NextResponse.next();
  if (!role(req)) {
    const page =
      req.headers.get("accept")?.includes("text/html") &&
      !req.nextUrl.pathname.startsWith("/api/");
    return new NextResponse(
      page
        ? `<!doctype html><html lang="en"><meta name="viewport" content="width=device-width,initial-scale=1"><title>VERITY · Research access</title>
    <style>body{background:#f6f5f0;color:#071b12;font:17px/1.45 Geist,Arial,sans-serif;margin:0}header{padding:12px 3%;background:white;font:bold 40px Arial;letter-spacing:-.075em}main{padding:6vw 3%}h1{font-size:clamp(36px,4vw,68px);font-weight:500;line-height:1.04;letter-spacing:-.048em}a{display:inline-block;padding:16px 22px;background:#bbacff;color:inherit;text-decoration:none}a:first-of-type{color:white;background:#071b12}</style>
    <header>VERITY</header><main><h1>Private research workspace</h1><p>Sign in with your research account to open this view. Public questions and saved examples are available without signing in.</p><a href="/">Back to Ask</a> <a href="/research">Sign in again ↗</a></main></html>`
        : "Private research workspace",
      {
        status: 401,
        headers: {
          "Content-Type": page
            ? "text/html; charset=utf-8"
            : "text/plain; charset=utf-8",
          "WWW-Authenticate": 'Basic realm="VERITY Research", charset="UTF-8"',
          "Cache-Control": "private, no-store",
        },
      },
    );
  }
  return NextResponse.next();
}
export const config = {
  matcher: ["/((?!_next/static|_next/image|.well-known/workflow/).*)"],
};
