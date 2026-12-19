import { connection } from "next/server";
import { ASSET_ID, fail, projectOf } from "@/lib/server/request";
import { studioJson } from "@/lib/server/studio";

export async function GET(request: Request, ctx: RouteContext<"/api/assets/[id]">) {
  await connection();
  const { id } = await ctx.params;
  if (!ASSET_ID.test(id)) return fail("bad asset id", 404);
  try {
    return Response.json(await studioJson(projectOf(request), ["asset", "show", id]));
  } catch (e) {
    return fail(e, 404);
  }
}
