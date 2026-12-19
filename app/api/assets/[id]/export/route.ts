import path from "node:path";
import { ASSET_ID, fail, projectOf, VERSION } from "@/lib/server/request";
import { studioJson } from "@/lib/server/studio";

/** Copy a version's package into a folder the owner chose (never overwrites: the CLI refuses). */
export async function POST(request: Request, ctx: RouteContext<"/api/assets/[id]/export">) {
  const { id } = await ctx.params;
  const body = (await request.json()) as { version?: string; to?: string };
  if (!ASSET_ID.test(id) || (body.version && !VERSION.test(body.version))) return fail("bad asset or version");
  const to = (body.to ?? "").trim();
  if (!to || !(path.isAbsolute(to) || to.startsWith("~"))) return fail("give an absolute destination folder");
  const args = ["asset", "export", id, "--to", to];
  if (body.version) args.push("--version", body.version);
  try {
    return Response.json(await studioJson(projectOf(request), args));
  } catch (e) {
    return fail(e);
  }
}
