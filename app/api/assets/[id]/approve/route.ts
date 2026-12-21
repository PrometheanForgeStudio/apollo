import { ASSET_ID, fail, projectOf, VERSION } from "@/lib/server/request";
import { studioJson } from "@/lib/server/studio";

/** Approve or reject an approval gate on one version of an asset. */
export async function POST(request: Request, ctx: { params: Promise<{ id: string }> }) {
  const { id } = await ctx.params;
  if (!ASSET_ID.test(id)) return fail("bad asset id", 404);
  const body = (await request.json()) as { version?: string; stage?: string; approve?: boolean; reject?: boolean; note?: string };
  if (!body.version || !VERSION.test(body.version)) return fail("bad version");
  if (!body.stage) return fail("stage is required");
  if (body.approve === body.reject) return fail("pass exactly one of approve or reject");
  const args = ["asset", "approve", id, body.version, body.stage];
  if (body.approve) args.push("--approve");
  if (body.reject) args.push("--reject");
  if (body.note !== undefined && body.note !== null) args.push("--note", String(body.note));
  try {
    return Response.json(await studioJson(projectOf(request), args));
  } catch (e) {
    return fail(e, 500);
  }
}
