import { connection } from "next/server";
import { kilnSummary } from "@/lib/server/integrations";
import { listModels } from "@/lib/server/models";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

export async function GET(request: Request) {
  await connection();
  const proj = project(request);
  const models = await listModels(proj);
  const kiln = await kilnSummary(proj, models.map((m) => m.name));
  return Response.json(models.map((m) => ({ ...m, kilnOpenNotes: kiln[m.name]?.open ?? null, kilnUrl: kiln[m.name]?.url ?? null })));
}
