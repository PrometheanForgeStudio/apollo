import path from "node:path";
import { ASSET_ID, fail, projectOf, VERSION } from "@/lib/server/request";
import { studioJson } from "@/lib/server/studio";

/** Steam AI-content disclosure report for one asset (or one version).
 *  Wraps `python -m tools asset disclosure <id> [--version v] --to <dir> [--format fmt] [--json]`.
 *  The destination folder is chosen by the owner; nothing is downloaded or sent remotely. */
type DisclosureSummary = {
  any_generative_ai: boolean;
  any_blocked_licence: boolean;
  steam_ai_disclosure_required: boolean;
};
type DisclosureReport = {
  ok?: boolean;
  summary: DisclosureSummary;
  exported_versions: unknown[];
};

export async function POST(request: Request, ctx: RouteContext<"/api/assets/[id]/disclosure">) {
  const { id } = await ctx.params;
  const body: unknown = await request.json().catch(() => null);
  const version = versionOf(body);
  const format = formatOf(body);
  const to = toOf(body);
  if (!ASSET_ID.test(id) || (version && !VERSION.test(version))) return fail("bad asset or version", 400);
  if (!to || !(path.isAbsolute(to) || to.startsWith("~"))) return fail("give an absolute destination folder", 400);
  const args = ["asset", "disclosure", id, "--to", to, "--format", format, "--json"];
  if (version) args.push("--version", version);
  try {
    const report = await studioJson<DisclosureReport>(projectOf(request), args);
    return Response.json({ ok: true, report });
  } catch (e) {
    return fail(e, 500);
  }
}

/** Read `body.version` when it is a string matching a version id; otherwise undefined. */
function versionOf(body: unknown): string | undefined {
  if (body && typeof body === "object" && "version" in body) {
    const v = (body as { version: unknown }).version;
    return typeof v === "string" ? v : undefined;
  }
  return undefined;
}

/** Read `body.format` when it is one of the allowed formats; otherwise "both". */
function formatOf(body: unknown): "json" | "md" | "both" {
  if (body && typeof body === "object" && "format" in body) {
    const f = (body as { format: unknown }).format;
    if (typeof f === "string" && (f === "json" || f === "md" || f === "both")) return f;
  }
  return "both";
}

/** Read `body.to` when it is a non-empty string; otherwise "". */
function toOf(body: unknown): string {
  if (body && typeof body === "object" && "to" in body) {
    const t = (body as { to: unknown }).to;
    return typeof t === "string" ? t : "";
  }
  return "";
}
