import { readFileSync, readdirSync } from "node:fs";
import fs from "node:fs/promises";
import path from "node:path";

/** Where per-project folders live: userdata/projects/<name>/ */
export const PROJECTS_DIR = path.join(process.cwd(), "userdata", "projects");

/** The project used when none is selected: keeps current env-based behavior. */
export const DEFAULT_PROJECT = "default";

export interface Project {
  name: string;
  /** Absolute path to the game repository root. */
  repoRoot: string;
  /** Optional path overrides keyed like tools/config/project.json paths. */
  paths?: Record<string, string>;
  createdAt: string;
}

function projectDir(name: string): string {
  return path.join(PROJECTS_DIR, name);
}

/** userdata/projects/<name>/.data — jobs, threads, decisions for this project. */
export function projectDataDir(name: string): string {
  return path.join(projectDir(name), ".data");
}

export function projectConfigPath(name: string): string {
  return path.join(projectDir(name), "project.json");
}

export function projectNameValid(name: string): boolean {
  return /^[a-z0-9][a-z0-9_-]*$/.test(name);
}

/** The default project's repository root: STUDIO_REPO_ROOT (set it in .env.local). */
export function defaultRepoRoot(): string {
  const root = process.env.STUDIO_REPO_ROOT;
  if (!root) throw new Error("STUDIO_REPO_ROOT is not set: put the game repository's path in .env.local");
  return path.resolve(root);
}

export function defaultProject(): Project {
  return {
    name: DEFAULT_PROJECT,
    repoRoot: defaultRepoRoot(),
    createdAt: "",
  };
}

function readJsonFile<T>(file: string): T | null {
  try {
    return JSON.parse(readFileSync(file, "utf8")) as T;
  } catch {
    return null;
  }
}

export function getProject(name: string): Project | null {
  if (name === DEFAULT_PROJECT) return defaultProject();
  const data = readJsonFile<Project>(projectConfigPath(name));
  if (!data) return null;
  return {
    name: data.name,
    repoRoot: path.resolve(data.repoRoot),
    paths: data.paths,
    createdAt: data.createdAt ?? "",
  };
}

export function listProjects(): Project[] {
  const out: Project[] = [defaultProject()];
  try {
    const names = readdirSync(PROJECTS_DIR);
    for (const name of names) {
      if (name === DEFAULT_PROJECT) continue;
      const p = getProject(name);
      if (p) out.push(p);
    }
  } catch {
    /* no projects folder yet */
  }
  return out;
}

export async function createProject(name: string, repoRoot: string): Promise<Project> {
  if (!projectNameValid(name)) throw new Error("bad project name: lowercase letters, numbers, dashes and underscores, must start with a letter or number");
  const dir = projectDir(name);
  await fs.mkdir(dir, { recursive: true });
  const config = {
    name,
    repo_root: path.resolve(repoRoot),
    paths: {},
  };
  await fs.writeFile(projectConfigPath(name), JSON.stringify(config, null, 1) + "\n");
  await fs.mkdir(projectDataDir(name), { recursive: true });
  return { name, repoRoot: path.resolve(repoRoot), paths: {}, createdAt: new Date().toISOString() };
}
