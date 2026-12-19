import { connection } from "next/server";
import { addEvent } from "@/lib/server/agents";
import type { ThreadEvent } from "@/lib/types";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

/** An agent shows the owner files, asks a question, or asks permission (from tools/studio). */
export async function POST(request: Request, ctx: RouteContext<"/api/threads/[id]/events">) {
  await connection();
  const { id } = await ctx.params;
  const body = (await request.json()) as Partial<ThreadEvent>;
  if (!body.type || !["show", "ask", "permission"].includes(body.type)) return Response.json({ error: "type must be show, ask or permission" }, { status: 400 });
  const paths = (body.paths ?? []).filter((p) => typeof p === "string" && !p.includes("..") && !p.startsWith("/"));
  try {
    const event = await addEvent(project(request), id, {
      type: body.type,
      text: String(body.text ?? "").slice(0, 4000),
      paths,
      options: (body.options ?? []).map(String).slice(0, 8),
      input: body.input,
    });
    return Response.json(event);
  } catch (error) {
    return Response.json({ error: (error as Error).message }, { status: 404 });
  }
}
