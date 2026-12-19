import { connection } from "next/server";
import { kilnNotes } from "@/lib/server/integrations";
import { readModel } from "@/lib/server/models";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function GET(_request: Request, ctx: RouteContext<"/api/models/[name]">) {
  await connection();
  const { name } = await ctx.params;
  const model = await readModel(project(_request), name);
  if (!model) return Response.json({ error: "No such model" }, { status: 404 });
  return Response.json({ model, kiln: await kilnNotes(project(_request), name) });
}
