import { NextResponse, type NextRequest } from "next/server";

/*
  Sends /api/workspace/ to the Django API so the browser only ever talks to this site (first-party cookies, no CORS).
  It also tells the API who the visitor really is: the shared secret proves the request came from here, and
  X-Client-IP carries the address Vercel saw, so sign-in throttling counts people instead of this proxy.
*/
const api = (process.env.DJANGO_API_URL ?? "").replace(/\/+$/, "");
const secret = process.env.DOCUTRUST_ORIGIN_SECRET ?? "";

export function proxy(request: NextRequest) {
  if (!api) return NextResponse.next();
  const headers = new Headers(request.headers);
  headers.delete("x-origin-verify");
  headers.delete("x-client-ip");
  if (secret) {
    headers.set("x-origin-verify", secret);
    const visitor = request.headers.get("x-forwarded-for")?.split(",")[0]?.trim();
    if (visitor) headers.set("x-client-ip", visitor);
  }
  const target = new URL(request.nextUrl.pathname + request.nextUrl.search, api);
  return NextResponse.rewrite(target, { request: { headers } });
}

export const config = { matcher: "/api/workspace/:path*" };
