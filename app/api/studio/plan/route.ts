import { fail, PARAM_NAME, projectOf } from "@/lib/server/request";
import { studioJson } from "@/lib/server/studio";

/** Resolve a pipeline's stages and providers for these params, without running anything. */
export async function POST(request: Request) {
  const body = (await request.json()) as { pipeline?: string; params?: Record<string, string> };
  if (!body.pipeline || !/^[a-z0-9-]+$/.test(body.pipeline)) return fail("pipeline is required");
  const args = ["pipeline", "plan", body.pipeline];
  for (const [k, v] of Object.entries(body.params ?? {})) {
    if (!PARAM_NAME.test(k)) return fail(`bad parameter name ${k}`);
    if (v !== "" && v !== null && v !== undefined) args.push("--param", `${k}=${v}`);
  }
  try {
    return Response.json(await studioJson(projectOf(request), args));
  } catch (e) {
    return fail(e, 500);
  }
}
