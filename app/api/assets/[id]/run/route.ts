import { ASSET_ID, fail, PARAM_NAME, projectOf, VERSION } from "@/lib/server/request";
import { startToolJob } from "@/lib/server/scheduler";

/** Run a pipeline as a new version: a job running `python -m tools asset run <id> --param k=v ...`. */
export async function POST(request: Request, ctx: RouteContext<"/api/assets/[id]/run">) {
  const { id } = await ctx.params;
  if (!ASSET_ID.test(id)) return fail("bad asset id", 404);
  const body = (await request.json()) as { pipeline?: string; params?: Record<string, unknown>; fromVersion?: string; allowRemote?: boolean };
  const pipeline = body.pipeline ?? "prop-3d";
  if (!/^[a-z0-9-]+$/.test(pipeline)) return fail("bad pipeline");
  const args = ["asset", "run", id, "--pipeline", pipeline];
  if (body.fromVersion) {
    if (!VERSION.test(body.fromVersion)) return fail("bad version");
    args.push("--from-version", body.fromVersion);
  }
  for (const [k, v] of Object.entries(body.params ?? {})) {
    if (!PARAM_NAME.test(k)) return fail(`bad parameter name ${k}`);
    if (v === null || v === undefined || v === "") continue;
    const text = String(v);
    if (text.length > 20000) return fail(`${k} is too long`);
    args.push("--param", `${k}=${text}`);
  }
  if (body.allowRemote) args.push("--allow-remote");
  try {
    return Response.json(await startToolJob(projectOf(request), args));
  } catch (e) {
    return fail(e);
  }
}
