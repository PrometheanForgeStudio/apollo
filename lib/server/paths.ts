import "server-only";
import { readFileSync, statSync } from "node:fs";
import { readdir as fsReaddirAsync } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { defaultRepoRoot, getProject, projectDataDir } from "@/lib/projects";

/** Directory containing the tools Python package (self-contained backend). (Shared.) */
export const BACKEND_DIR = path.resolve(process.env.BACKEND_DIR ?? path.join(process.cwd(), "backend"));

/** A project with no name set: keeps the current env-based behaviour. */
export const NO_PROJECT = "default";

/**
 * The repository root for a project.
 *   - default project: STUDIO_REPO_ROOT env (current behaviour).
 *   - named project: the repo_root stored in userdata/projects/<name>/project.json.
 */
export function repoRoot(project = NO_PROJECT): string {
  const p = getProject(project);
  return p ? p.repoRoot : defaultRepoRoot();
}

/** The paths block of a project's tools/config/project.json (may be {}). */
export function projectPaths(project = NO_PROJECT): Record<string, string> {
  const p = getProject(project);
  if (p?.paths) return p.paths;
  // The game repo's own tools/config/project.json if it has one, else the backend's (the same file
  // `python -m tools` reads), so the web app and the Python tools agree on every folder.
  for (const file of [path.join(repoRoot(project), "tools", "config", "project.json"), path.join(BACKEND_DIR, "tools", "config", "project.json")]) {
    try {
      return (JSON.parse(readFileSync(file, "utf8")).paths as Record<string, string>) || {};
    } catch {
      continue;
    }
  }
  return {};
}

/** Expand a leading ~ to the home folder (config files are shared between machines). */
export function expandHome(value: string): string {
  return value === "~" || value.startsWith("~/") || value.startsWith("~\\") ? path.join(os.homedir(), value.slice(1)) : value;
}

function pathFor(project: string, key: string, defaultRel: string): string {
  const overrides = projectPaths(project);
  const value = overrides[key] ? expandHome(overrides[key]) : "";
  if (value) return path.isAbsolute(value) ? value : path.resolve(repoRoot(project), value);
  return path.resolve(repoRoot(project), defaultRel);
}

/** Where source-assets lives (may be outside repo root). */
export function sourceAssetsDir(project = NO_PROJECT): string {
  return pathFor(project, "source_assets", "source-assets");
}

/** Where generated outputs live (may be outside repo root). */
export function generatedDir(project = NO_PROJECT): string {
  return pathFor(project, "generated", "source-assets/generated");
}

/** Where model approvals live (may be outside repo root). */
export function modelsDir(project = NO_PROJECT): string {
  return pathFor(project, "models", "source-assets/models");
}

/** Jobs, logs and agent threads. Local only (gitignored), one folder per project. */
export function dataDir(project = NO_PROJECT): string {
  if (project === NO_PROJECT) return path.join(process.cwd(), ".data");
  return projectDataDir(project);
}

/** Python that runs `python -m tools`. (Shared across projects.) */
export const PYTHON = process.env.STUDIO_PYTHON ?? "python3";


/** PYTHONPATH used when spawning tool jobs so `python -m tools` resolves from here. (Shared.) */
export const TOOLS_PYTHONPATH = path.join(BACKEND_DIR);

/** Folders the browser may read files from. Relative to repo unless absolute (source-assets is outside repo). */
export function readableRoots(project = NO_PROJECT): Array<string | { absolute: string }> {
  return [
    "docs",
    "tools/manifests",
    "unreal/game/Saved/Screenshots",
    { absolute: sourceAssetsDir(project) },
  ];
}

/** Folders scanned for files a job made or changed. Relative to repo unless absolute. */
export function outputRoots(project = NO_PROJECT): Array<string | { absolute: string }> {
  return [
    "tools/manifests",
    "docs/07-production",
    { absolute: sourceAssetsDir(project) },
  ];
}

/** Resolve a readable root to an absolute path. */
function resolveRoot(root: string | { absolute: string }, project: string): string {
  if (typeof root === "string") return path.resolve(repoRoot(project), root);
  return path.resolve(root.absolute);
}

/**
 * Resolve a path the browser asked for, or null when it leaves the
 * readable folders (no `..` tricks, no absolute paths, no symlink games on the name).
 * Paths starting with `source-assets/` resolve against sourceAssetsDir (outside repo);
 * everything else resolves against repoRoot.
 */
export function resolveReadable(project: string, relative: string): string | null {
  if (!relative || relative.includes("\0")) return null;
  const assets = sourceAssetsDir(project);
  const root = repoRoot(project);
  if (relative === "source-assets") {
    const absRoot = path.resolve(assets);
    let stat;
    try {
      stat = statSync(absRoot);
    } catch {
      return null;
    }
    if (!stat.isDirectory()) return null;
    return absRoot;
  }
  if (relative.startsWith("source-assets/")) {
    const absolute = path.resolve(assets, relative.slice("source-assets/".length));
    const rel = path.relative(assets, absolute);
    if (rel.startsWith("..") || path.isAbsolute(rel)) return null;
    const absRoot = path.resolve(assets);
    const ok = absolute.startsWith(absRoot + path.sep) || absolute === absRoot;
    return ok ? absolute : null;
  }
  const absolute = path.resolve(root, relative);
  const rel = path.relative(root, absolute);
  if (rel.startsWith("..") || path.isAbsolute(rel)) return null;
  const posix = rel.split(path.sep).join("/");
  const allowed = readableRoots(project).some((root) => {
    const absRoot = resolveRoot(root, project);
    const relRoot = path.relative(repoRoot(project), absRoot);
    if (!relRoot.startsWith("..") && !path.isAbsolute(relRoot)) {
      const relRootPosix = relRoot.split(path.sep).join("/");
      return posix === relRootPosix || posix.startsWith(relRootPosix + "/");
    }
    return absolute.startsWith(absRoot + path.sep) || absolute === absRoot;
  });
  return allowed ? absolute : null;
}

/** List files under a directory, recursing limited depth. */
export async function* walkDir(dir: string, maxDepth: number): AsyncGenerator<string> {
  const entries = await fsReaddirAsync(dir, { withFileTypes: true });
  for (const entry of entries) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (maxDepth > 0) {
        yield* walkDir(full, maxDepth - 1);
      }
    } else {
      yield full;
    }
  }
}

export function repoRelative(project: string, absolute: string): string {
  const absRoot = path.resolve(sourceAssetsDir(project));
  if (absolute.startsWith(absRoot + path.sep) || absolute === absRoot) {
    return "source-assets" + absolute.slice(absRoot.length).split(path.sep).join("/");
  }
  return path.relative(repoRoot(project), absolute).split(path.sep).join("/");
}
