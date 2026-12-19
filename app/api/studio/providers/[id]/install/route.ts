import { connection } from "next/server";
import { fail, projectOf } from "@/lib/server/request";
import { startToolJob } from "@/lib/server/scheduler";

/** Start a `python -m tools provider install <id>` job that downloads/installs a missing provider. */
export async function POST(
  request: Request,
  ctx: RouteContext<"/api/studio/providers/[id]/install">,
) {
  await connection();
  const { id } = await ctx.params;
  if (!/^[a-z0-9][a-z0-9_-]*$/.test(id)) return fail("bad provider id", 400);
  try {
    return Response.json(await startToolJob(projectOf(request), ["provider", "install", id]));
  } catch (e) {
    return fail(e, 500);
  }
}
