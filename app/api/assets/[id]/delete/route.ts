import { connection } from "next/server";
import { ASSET_ID, fail, projectOf } from "@/lib/server/request";
import { studioJson } from "@/lib/server/studio";

export async function DELETE(request: Request, ctx: RouteContext<"/api/assets/[id]/delete">) {
  await connection();
  const { id } = await ctx.params;
  if (!ASSET_ID.test(id)) return fail("bad asset id", 400);
  try {
    const body = await studioJson<{ ok: boolean; id: string; error?: string }>(projectOf(request), ["asset", "delete", id, "--yes"]);
    if (!body.ok) return fail(body.error ?? `could not delete ${id}`, 500);
    return Response.json({ ok: true, id });
  } catch (e) {
    return fail(e, 500);
  }
}
