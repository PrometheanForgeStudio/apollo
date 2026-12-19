import { NextResponse, type NextRequest } from "next/server";
import { COOKIE, sessionValue } from "@/lib/session";

/*
 * The Studio runs commands and agents on this machine, so only pages it served itself may call it.
 * The Host check stops DNS rebinding (an outside site renamed to 127.0.0.1); the Origin check
 * stops another site's page from posting to localhost.
 *
 * Remote use (a phone over Tailscale) is off unless STUDIO_TOKEN (a long secret) and STUDIO_HOSTS
 * (the names it is opened by, comma-separated) are set. Those hosts then need the login cookie on
 * every path; localhost never does.
 */
const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1", "[::1]"]);
const TOKEN = process.env.STUDIO_TOKEN ?? "";
const REMOTE_HOSTS = new Set(
  TOKEN.length >= 24
    ? (process.env.STUDIO_HOSTS ?? "")
        .split(",")
        .map((h) => h.trim().toLowerCase())
        .filter(Boolean)
    : [],
);
function hostname(value: string | null): string | null {
  if (!value) return null;
  try {
    return new URL(value.includes("://") ? value : `http://${value}`).hostname;
  } catch {
    return null;
  }
}

function same(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

export async function proxy(request: NextRequest) {
  const host = hostname(request.headers.get("host"));
  const local = !!host && LOCAL_HOSTS.has(host);
  const remote = !!host && REMOTE_HOSTS.has(host);
  if (!local && !remote) {
    return new NextResponse("Apollo only answers on localhost", { status: 403 });
  }
  const origin = request.headers.get("origin");
  if (origin && origin !== "null") {
    const from = hostname(origin);
    if (!from || !(LOCAL_HOSTS.has(from) || REMOTE_HOSTS.has(from)) || new URL(origin).host !== request.headers.get("host")) {
      return new NextResponse("Cross-site request refused", { status: 403 });
    }
  } else if (origin === "null" && request.method !== "GET") {
    return new NextResponse("Cross-site request refused", { status: 403 });
  }
  if (request.method !== "GET" && request.method !== "HEAD") {
    const site = request.headers.get("sec-fetch-site");
    if (site && site !== "same-origin" && site !== "none") {
      return new NextResponse("Cross-site request refused", { status: 403 });
    }
  }
  if (remote) {
    const path = request.nextUrl.pathname;
    const open = path === "/login" || path === "/api/login" || path.startsWith("/_next/") || path === "/favicon.ico";
    const cookie = request.cookies.get(COOKIE)?.value ?? "";
    if (!open && !same(cookie, await sessionValue())) {
      if (path.startsWith("/api/")) return new NextResponse("Log in first", { status: 401 });
      return NextResponse.redirect(new URL(`/login?next=${encodeURIComponent(path)}`, request.url));
    }
  }
  return NextResponse.next();
}

export const config = {
  // Every path, so remote hosts need the login for pages too.
  matcher: "/((?!_next/static|_next/image).*)",
};
