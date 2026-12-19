import { connection } from "next/server";
import { ASSET_ID, fail, projectOf, VERSION } from "@/lib/server/request";
import { studioJson } from "@/lib/server/studio";

export async function GET(request: Request, ctx: RouteContext<"/api/assets/[id]/versions/[version]">) {
  await connection();
  const { id, version } = await ctx.params;
  if (!ASSET_ID.test(id) || !VERSION.test(version)) return fail("bad asset or version", 404);
  try {
    return Response.json(await studioJson(projectOf(request), ["asset", "show", id, "--version", version]));
  } catch (e) {
    return fail(e, 404);
  }
}
