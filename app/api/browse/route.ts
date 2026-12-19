import { connection } from "next/server";
import { browse } from "@/lib/server/browse";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function GET(request: Request) {
  await connection();
  const listing = await browse(project(request), new URL(request.url).searchParams.get("dir") ?? "");
  if (!listing) return Response.json({ error: "Not readable" }, { status: 403 });
  return Response.json(listing);
}
