import { connection } from "next/server";
import { answerEvent, readEvent } from "@/lib/server/agents";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function GET(_request: Request, ctx: RouteContext<"/api/threads/[id]/events/[eid]">) {
  await connection();
  const { id, eid } = await ctx.params;
  const event = await readEvent(project(_request), id, eid).catch(() => null);
  if (!event) return Response.json({ error: "No such question" }, { status: 404 });
  return Response.json(event);
}

/** The owner's answer: text for a question, allow true or false for a permission. */
export async function POST(request: Request, ctx: RouteContext<"/api/threads/[id]/events/[eid]">) {
  const { id, eid } = await ctx.params;
  const body = (await request.json()) as { text?: string; allow?: boolean };
  try {
    return Response.json(await answerEvent(project(request), id, eid, { text: String(body.text ?? "").slice(0, 4000), allow: body.allow }));
  } catch (error) {
    return Response.json({ error: (error as Error).message }, { status: 409 });
  }
}
