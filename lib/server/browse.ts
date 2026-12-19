import "server-only";
import fs from "node:fs/promises";
import path from "node:path";
import { fileKind, type FileKind } from "@/lib/files";
import { repoRelative, repoRoot, resolveReadable, readableRoots, sourceAssetsDir } from "./paths";

export interface Entry {
  name: string;
  path: string;
  dir: boolean;
  kind: FileKind | "dir";
  size: number;
  mtime: string;
}

function resolveEntryRoot(root: (string | { absolute: string }), project: string): string {
  if (typeof root === "string") return path.resolve(repoRoot(project), root);
  return path.resolve(root.absolute);
}

export async function browse(project: string, relative: string): Promise<{ path: string; entries: Entry[] } | null> {
  if (!relative) {
    const entries: Entry[] = [];
    for (const root of readableRoots(project)) {
      const absRoot = resolveEntryRoot(root, project);
      const name = typeof root === "string" ? root : "source-assets";
      const stat = await fs.stat(absRoot).catch(() => null);
      if (stat?.isDirectory()) {
        entries.push({ name, path: name, dir: true, kind: "dir", size: 0, mtime: stat.mtime.toISOString() });
      }
    }
    return { path: "", entries };
  }
  const absolute = resolveReadable(project, relative);
  if (!absolute) return null;
  let names;
  try {
    names = await fs.readdir(absolute, { withFileTypes: true });
  } catch {
    return null;
  }
  const entries: Entry[] = [];
  for (const d of names) {
    if (d.name.startsWith(".") || d.name === "__pycache__") continue;
    const full = path.join(absolute, d.name);
    const stat = await fs.stat(full).catch(() => null);
    if (!stat) continue;
    entries.push({
      name: d.name,
      path: repoRelative(project, full),
      dir: stat.isDirectory(),
      kind: stat.isDirectory() ? "dir" : fileKind(d.name),
      size: stat.size,
      mtime: stat.mtime.toISOString(),
    });
  }
  entries.sort((a, b) => (a.dir === b.dir ? a.name.localeCompare(b.name) : a.dir ? -1 : 1));
  return { path: repoRelative(project, absolute), entries };
}

/** The newest pictures, models and sounds under source-assets, for the dashboard. */
export async function recentFiles(project = "default", limit = 24): Promise<Entry[]> {
  const found: Entry[] = [];
  async function walk(dir: string, depth: number) {
    if (depth > 7) return;
    const names = await fs.readdir(dir, { withFileTypes: true }).catch(() => []);
    for (const d of names) {
      if (d.name.startsWith(".") || d.name === "__pycache__" || d.name === "cache") continue;
      const full = path.join(dir, d.name);
      if (d.isDirectory()) await walk(full, depth + 1);
      else {
        const kind = fileKind(d.name);
        if (kind !== "image" && kind !== "model" && kind !== "audio") continue;
        const stat = await fs.stat(full).catch(() => null);
        if (stat) found.push({ name: d.name, path: repoRelative(project, full), dir: false, kind, size: stat.size, mtime: stat.mtime.toISOString() });
      }
    }
  }
  await walk(sourceAssetsDir(project), 0);
  return found.sort((a, b) => b.mtime.localeCompare(a.mtime)).slice(0, limit);
}

export async function manifests(project = "default"): Promise<string[]> {
  const dir = path.join(repoRoot(project), "tools", "manifests");
  const names = await fs.readdir(dir).catch(() => [] as string[]);
  return names.filter((n) => n.endsWith(".json")).sort().map((n) => `tools/manifests/${n}`);
}
