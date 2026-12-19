import { connection } from "next/server";
import { renameThread } from "@/lib/server/agents";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function POST(request: Request, ctx: RouteContext<"/api/threads/[id]/rename">) {
  await connection();
  const { id } = await ctx.params;
  const { title } = (await request.json()) as { title?: string };
  if (!title?.trim()) return Response.json({ error: "Title required" }, { status: 400 });
  const thread = await renameThread(project(request), id, title);
  if (!thread) return Response.json({ error: "No such conversation" }, { status: 404 });
  return Response.json(thread);
}
