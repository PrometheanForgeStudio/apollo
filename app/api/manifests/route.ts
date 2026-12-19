import { connection } from "next/server";
import { manifests } from "@/lib/server/browse";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function GET(request: Request) {
  await connection();
  return Response.json(await manifests(project(request)));
}
