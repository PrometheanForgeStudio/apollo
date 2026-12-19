import { connection } from "next/server";
import { REGISTER, registerRows, rowsFor } from "@/lib/server/register";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

/** Asset register rows: all, or ?for=<model name>. */
export async function GET(request: Request) {
  await connection();
  const name = new URL(request.url).searchParams.get("for");
  if (name && !/^[\w-]+$/.test(name)) return Response.json({ error: "Bad name" }, { status: 400 });
  return Response.json({ file: REGISTER, rows: name ? await rowsFor(project(request), name) : await registerRows(project(request)) });
}
