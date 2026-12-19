import { connection } from "next/server";
import { continueThread, readThread } from "@/lib/server/agents";
import { readJob } from "@/lib/server/jobs";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function GET(_request: Request, ctx: RouteContext<"/api/threads/[id]">) {
  await connection();
  const { id } = await ctx.params;
  const thread = await readThread(project(_request), id).catch(() => null);
  if (!thread) return Response.json({ error: "No such conversation" }, { status: 404 });
  return Response.json({ thread, jobs: thread.turns.map((t) => readJob(t.jobId, project(_request))) });
}

export async function POST(request: Request, ctx: RouteContext<"/api/threads/[id]">) {
  const { id } = await ctx.params;
  const { prompt } = (await request.json()) as { prompt?: string };
  if (!prompt?.trim()) return Response.json({ error: "Write a message first" }, { status: 400 });
  try {
    return Response.json(await continueThread(project(request), id, prompt.trim()));
  } catch (error) {
    return Response.json({ error: (error as Error).message }, { status: 409 });
  }
}
