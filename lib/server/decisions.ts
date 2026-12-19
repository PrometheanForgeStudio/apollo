import "server-only";
import { createHash } from "node:crypto";
import fs from "node:fs/promises";
import path from "node:path";
import { dataDir, sourceAssetsDir } from "./paths";

/**
 * The owner's checkpoint decisions while making an asset, before Kiln Studio takes over:
 * which front concept, that the side views are right, that the raw mesh is worth cleaning.
 * Each records the file it was about (and its hash), so a newer file is not taken as approved.
 */
export type Checkpoint = "front" | "views" | "mesh";
export interface Decision {
  at: string;
  file?: string;
  sha256?: string;
  note?: string;
}
export type Decisions = Partial<Record<Checkpoint, Decision>>;

export function decisionsDir(project = "default"): string {
  return path.join(dataDir(project), "decisions");
}

export const conceptsDir = (project = "default"): string => path.join(sourceAssetsDir(project), "generated", "concepts");

function file(project: string, name: string): string {
  if (!/^[a-z0-9][a-z0-9_-]*$/.test(name)) throw new Error("bad asset name");
  return path.join(decisionsDir(project), `${name}.json`);
}

export async function hashOf(project: string, rel: string): Promise<string | undefined> {
  try {
    return createHash("sha256").update(await fs.readFile(rel)).digest("hex");
  } catch {
    return undefined;
  }
}

/** Decisions still standing: one about a file that changed since is dropped. */
export async function readDecisions(project: string, name: string): Promise<Decisions> {
  let all: Decisions = {};
  try {
    all = JSON.parse(await fs.readFile(file(project, name), "utf8"));
  } catch {
    return {};
  }
  const out: Decisions = {};
  for (const [k, d] of Object.entries(all) as [Checkpoint, Decision][]) {
    if (d.file && d.sha256 && (await hashOf(project, d.file)) !== d.sha256) continue;
    out[k] = d;
  }
  return out;
}

export async function decide(project: string, name: string, checkpoint: Checkpoint, decision: Omit<Decision, "at" | "sha256"> | null): Promise<Decisions> {
  let all: Decisions = {};
  try {
    all = JSON.parse(await fs.readFile(file(project, name), "utf8"));
  } catch {
    /* first decision */
  }
  if (decision) all[checkpoint] = { ...decision, at: new Date().toISOString(), sha256: decision.file ? await hashOf(project, decision.file) : undefined };
  else delete all[checkpoint];
  // A new front makes the later decisions stale.
  if (checkpoint === "front") delete all.views;
  if (checkpoint === "front" || checkpoint === "views") delete all.mesh;
  await fs.mkdir(decisionsDir(project), { recursive: true });
  await fs.writeFile(file(project, name), JSON.stringify(all, null, 1));
  return readDecisions(project, name);
}

/** Approve front candidate N: copy <name>_cand<N>_concept.png over <name>_concept.png, as the pipeline expects. */
export async function pickCandidate(project: string, name: string, index: number): Promise<Decisions> {
  if (!Number.isInteger(index) || index < 1 || index > 12) throw new Error("bad candidate number");
  const from = path.join(conceptsDir(project), `${name}_cand${index}_concept.png`);
  const to = path.join(conceptsDir(project), `${name}_concept.png`);
  await fs.copyFile(from, to);
  return decide(project, name, "front", { file: to, note: `candidate ${index}` });
}
