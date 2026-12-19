import { connection } from "next/server";
import { integrations } from "@/lib/server/integrations";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function GET(request: Request) {
  await connection();
  return Response.json(await integrations(project(request), new URL(request.url).searchParams.has("refresh")));
}
