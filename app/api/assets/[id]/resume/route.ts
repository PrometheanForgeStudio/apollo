import { ASSET_ID, fail, projectOf, VERSION } from "@/lib/server/request";
import { startToolJob } from "@/lib/server/scheduler";

export async function POST(request: Request, ctx: RouteContext<"/api/assets/[id]/resume">) {
  const { id } = await ctx.params;
  const body = (await request.json()) as { version?: string };
  if (!ASSET_ID.test(id) || !body.version || !VERSION.test(body.version)) return fail("bad asset or version");
  try {
    return Response.json(await startToolJob(projectOf(request), ["asset", "resume", id, body.version]));
  } catch (e) {
    return fail(e);
  }
}
