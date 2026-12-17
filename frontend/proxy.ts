import { NextRequest, NextResponse } from "next/server";
import { role } from "./internal";
export function proxy(req: NextRequest) {
  if (!role(req))
    return new NextResponse("Private research workspace", {
      status: 401,
      headers: {
        "WWW-Authenticate": 'Basic realm="VERITY Research", charset="UTF-8"',
        "Cache-Control": "private, no-store",
      },
    });
  return NextResponse.next();
}
export const config = {
  matcher: ["/((?!_next/static|_next/image|.well-known/workflow/).*)"],
};
