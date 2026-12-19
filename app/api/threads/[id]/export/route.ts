import { connection } from "next/server";
import { exportThread } from "@/lib/server/agents";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function GET(_request: Request, ctx: RouteContext<"/api/threads/[id]/export">) {
  await connection();
  const { id } = await ctx.params;
  const format = (new URL(_request.url).searchParams.get("format") as "json" | "markdown") ?? "json";
  const data = await exportThread(project(_request), id, format);
  if (data === null) return Response.json({ error: "No such conversation" }, { status: 404 });
  const headers: HeadersInit = { "Content-Type": format === "json" ? "application/json" : "text/markdown" };
  return new Response(data, { headers });
}
