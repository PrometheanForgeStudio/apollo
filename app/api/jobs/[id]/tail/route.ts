import { connection } from "next/server";
import { logPath, readJob, tail } from "@/lib/server/jobs";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function GET(_request: Request, ctx: RouteContext<"/api/jobs/[id]/tail">) {
  await connection();
  const { id } = await ctx.params;
  const proj = project(_request);
  if (!readJob(id, proj, { light: true })) return Response.json({ error: "No such job" }, { status: 404 });
  return Response.json({ text: (await tail(logPath(id, proj), 12000)).replace(/\x1b\[[0-9;]*m/g, "") });
}
