import { connection } from "next/server";
import { searchThreads } from "@/lib/server/agents";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function GET(request: Request) {
  await connection();
  const query = new URL(request.url).searchParams.get("q") ?? "";
  const threads = await searchThreads(project(request), query);
  return Response.json(threads);
}
