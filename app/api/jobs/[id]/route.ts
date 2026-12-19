import { connection } from "next/server";
import { cancelJob, jobOutputs, readJob, runQueuedNow } from "@/lib/server/jobs";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function GET(_request: Request, ctx: RouteContext<"/api/jobs/[id]">) {
  await connection();
  const { id } = await ctx.params;
  const job = readJob(id, project(_request));
  if (!job) return Response.json({ error: "No such job" }, { status: 404 });
  return Response.json({ job, outputs: await jobOutputs(job, project(_request)) });
}

/** {action: "run-now"}: start a queued job now, ahead of the heavy one. The page asks the owner first. */
export async function PATCH(request: Request, ctx: RouteContext<"/api/jobs/[id]">) {
  const { id } = await ctx.params;
  const body = (await request.json()) as { action?: string };
  if (body.action !== "run-now") return Response.json({ error: "Unknown action" }, { status: 400 });
  const job = runQueuedNow(id, project(request));
  if (!job) return Response.json({ error: "That job is not waiting" }, { status: 409 });
  return Response.json(job);
}

/** Stop the job. The page asks the owner first. */
export async function DELETE(request: Request, ctx: RouteContext<"/api/jobs/[id]">) {
  const { id } = await ctx.params;
  const job = await cancelJob(id, project(request));
  if (!job) return Response.json({ error: "No such job" }, { status: 404 });
  return Response.json(job);
}
