import { connection } from "next/server";
import { studioJson } from "@/lib/server/studio";
import { defaultRepoRoot, listProjects } from "@/lib/projects";
import fs from "node:fs";

/** One-shot snapshot for the first-run setup wizard: machine, tool readiness,
 *  and whether a project is already configured with a valid repository root. */
export async function GET(request: Request) {
  await connection();
  const project = new URL(request.url).searchParams.get("project") ?? "default";
  const data = await studioJson<{ hardware?: unknown; providers?: unknown[] }>(project, ["provider", "list"]);

  const hw: unknown = data.hardware ?? null;
  const rawProviders: unknown = data.providers;
  const pList: unknown[] = Array.isArray(rawProviders) ? rawProviders : [];
  const levels: Record<string, number> = { suitable: 0, reduced: 0, "not-installed": 0, external: 0, "other-machine": 0, unsupported: 0 };
  for (const p of pList) {
    let lvl = "other-machine";
    if (p && typeof p === "object" && "assessment" in p) {
      const a = (p as { assessment?: unknown }).assessment;
      if (a && typeof a === "object" && "level" in a) {
        const lv = (a as { level?: unknown }).level;
        if (typeof lv === "string") lvl = lv;
      }
    }
    levels[lvl] = (levels[lvl] ?? 0) + 1;
  }

  let configured = false;
  let repoRoot = "";
  let rootExists = false;
  try {
    repoRoot = defaultRepoRoot();
    rootExists = fs.existsSync(repoRoot) && fs.statSync(repoRoot).isDirectory();
    configured = rootExists;
  } catch {
    /* STUDIO_REPO_ROOT not set */
  }

  // A named project with a valid root also counts as configured.
  for (const p of listProjects()) {
    if (p.name !== "default" && fs.existsSync(p.repoRoot) && fs.statSync(p.repoRoot).isDirectory()) {
      configured = true;
      break;
    }
  }

  return Response.json({
    project: { name: project, repoRoot, configured, rootExists },
    hardware: hw,
    providers: {
      total: pList.length,
      suitable: levels.suitable,
      reduced: levels.reduced,
      notInstalled: levels["not-installed"],
      external: levels.external,
      other: levels["other-machine"] + levels.unsupported,
    },
    configured,
  });
}
