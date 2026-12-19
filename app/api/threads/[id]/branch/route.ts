import { connection } from "next/server";
import { branchThread } from "@/lib/server/agents";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function POST(request: Request, ctx: RouteContext<"/api/threads/[id]/branch">) {
  await connection();
  const { id } = await ctx.params;
  const body = (await request.json()) as { turnIndex: number; prompt: string; runner?: string; role?: string; model?: string; mode?: string };
  if (!body.prompt?.trim()) return Response.json({ error: "Prompt required" }, { status: 400 });
  if (typeof body.turnIndex !== "number") return Response.json({ error: "turnIndex required" }, { status: 400 });
  try {
    const thread = await branchThread(project(request), { sourceThreadId: id, ...body });
    return Response.json(thread);
  } catch (error) {
    return Response.json({ error: (error as Error).message }, { status: 400 });
  }
}
