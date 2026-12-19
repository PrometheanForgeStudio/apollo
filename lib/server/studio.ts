import "server-only";
import { execFile } from "node:child_process";
import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";
import { promisify } from "node:util";
import { projectConfigPath } from "@/lib/projects";
import { PYTHON, sourceAssetsDir, TOOLS_PYTHONPATH } from "./paths";

const run = promisify(execFile);

/** Run a read-only studio command (`hardware`, `provider list`, `asset show`...) and parse its --json output. */
export async function studioJson<T>(project: string, args: string[]): Promise<T> {
  const env: NodeJS.ProcessEnv = { ...process.env, PYTHONPATH: TOOLS_PYTHONPATH, PYTHONUNBUFFERED: "1" };
  if (project !== "default") env.PROJECT_CONFIG = projectConfigPath(project);
  try {
    const { stdout } = await run(PYTHON, ["-m", "tools", ...args, "--json"], {
      cwd: TOOLS_PYTHONPATH, env, maxBuffer: 32 * 1024 * 1024, timeout: 60_000, windowsHide: true,
    });
    return JSON.parse(stdout) as T;
  } catch (error) {
    const e = error as { stdout?: string; stderr?: string; message: string };
    if (e.stdout) {
      try {
        return JSON.parse(e.stdout) as T;
      } catch {
        /* fall through */
      }
    }
    throw new Error((e.stderr || e.message).trim().split("\n").slice(-3).join(" "));
  }
}

const UPLOAD_TYPES = new Set([".png", ".jpg", ".jpeg", ".webp", ".glb", ".wav", ".ogg"]);
export const UPLOAD_LIMIT = 512 * 1024 * 1024;

/** Save an uploaded source file under source-assets/uploads/; returns its absolute path. */
export async function saveUpload(project: string, name: string, data: ArrayBuffer): Promise<string> {
  const ext = path.extname(name).toLowerCase();
  if (!UPLOAD_TYPES.has(ext)) throw new Error(`cannot upload ${ext || "files without an extension"}: ${[...UPLOAD_TYPES].join(", ")}`);
  if (data.byteLength > UPLOAD_LIMIT) throw new Error("file is larger than 512 MB");
  const safe = path.basename(name).replace(/[^\w.-]+/g, "_").slice(-80);
  const dir = path.join(sourceAssetsDir(project), "uploads");
  await mkdir(dir, { recursive: true });
  const file = path.join(dir, `${crypto.randomUUID().slice(0, 8)}-${safe}`);
  await writeFile(file, Buffer.from(data));
  return file;
}

const libraryCache = new Map<string, { dir: string; at: number }>();

/** The asset library folder, as the Python tools resolve it (APOLLO_LIBRARY or <source_assets>/library). */
export async function libraryDir(project: string): Promise<string> {
  const hit = libraryCache.get(project);
  if (hit && Date.now() - hit.at < 60_000) return hit.dir;
  const { library } = await studioJson<{ library: string }>(project, ["asset", "list"]);
  libraryCache.set(project, { dir: library, at: Date.now() });
  return library;
}

/** The absolute path of a file in one asset version, or null if the relative path leaves that version's folder. */
export async function libraryFile(project: string, assetId: string, version: string, relative: string): Promise<string | null> {
  const base = path.resolve(await libraryDir(project), assetId, version);
  const file = path.resolve(base, relative);
  return file.startsWith(base + path.sep) ? file : null;
}
