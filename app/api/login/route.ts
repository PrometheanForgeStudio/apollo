import { COOKIE, sessionValue } from "@/lib/session";

const attempts = new Map<string, number[]>();

/** Remote login: the STUDIO_TOKEN typed on the phone sets a session cookie. */
export async function POST(request: Request) {
  const token = process.env.STUDIO_TOKEN ?? "";
  if (token.length < 24) return Response.json({ error: "Remote use is off" }, { status: 404 });
  // Slow down guessing: five tries a minute per address.
  const who = request.headers.get("x-forwarded-for") ?? "peer";
  const now = Date.now();
  const recent = (attempts.get(who) ?? []).filter((t) => now - t < 60_000);
  if (recent.length >= 5) return Response.json({ error: "Too many tries; wait a minute" }, { status: 429 });
  attempts.set(who, [...recent, now]);
  const body = (await request.json().catch(() => ({}))) as { token?: string };
  if (body.token !== token) return Response.json({ error: "Wrong token" }, { status: 401 });
  const value = await sessionValue();
  return new Response(JSON.stringify({ ok: true }), {
    headers: {
      "Content-Type": "application/json",
      "Set-Cookie": `${COOKIE}=${value}; Path=/; HttpOnly; SameSite=Strict; Max-Age=${30 * 24 * 3600}${request.url.startsWith("https:") ? "; Secure" : ""}`,
    },
  });
}
