import "server-only";
import fs from "node:fs/promises";
import path from "node:path";
import { fileKind } from "@/lib/files";
import type { ModelRound, ModelRoundDetail, ModelSummary } from "@/lib/types";
import { modelsDir, repoRoot } from "./paths";

export function modelsBaseDir(project = "default"): string {
  return path.join(modelsDir(project), "models");
}

const rel = (project: string, ...parts: string[]) => ["models", ...parts].join("/");

async function readJson<T>(file: string): Promise<T | null> {
  try {
    return JSON.parse(await fs.readFile(file, "utf8"));
  } catch {
    return null;
  }
}

async function list(dir: string): Promise<string[]> {
  try {
    return (await fs.readdir(dir)).filter((n) => !n.startsWith("."));
  } catch {
    return [];
  }
}

function roundNumber(name: string): number {
  return Number(name.slice(1));
}

/** Models made with `python -m tools model` (those with a model.json). */
export async function listModels(project = "default"): Promise<ModelSummary[]> {
  const base = modelsBaseDir(project);
  const names = await list(base);
  const models: ModelSummary[] = [];
  for (const name of names.sort()) {
    const spec = await readJson<{ type?: string; brief?: string; height?: number }>(path.join(base, name, "model.json"));
    if (!spec) continue;
    const approval = await readJson<{ file: string; date: string; round: string; evidence: string }>(
      path.join(base, name, "approval.json"),
    );
    const rounds = (await list(path.join(base, name, "review")))
      .filter((n) => /^b\d+$/.test(n))
      .sort((a, b) => roundNumber(b) - roundNumber(a));
    const refs = (await list(path.join(base, name, "ref")))
      .filter((n) => fileKind(n) === "image")
      .sort()
      .map((n) => rel(project, name, "ref", n));
    let thumbnail: string | null = null;
    for (const round of rounds) {
      const sheets = await list(path.join(base, name, "review", round, "sheets"));
      if (sheets.includes("all.png")) {
        thumbnail = rel(project, name, "review", round, "sheets", "all.png");
        break;
      }
    }
    thumbnail ??= refs.find((r) => r.endsWith("/front.png")) ?? refs[0] ?? null;
    models.push({
      name,
      type: spec.type ?? "model",
      brief: spec.brief ?? "",
      height: spec.height ?? null,
      approved: approval,
      rounds,
      refs,
      thumbnail,
    });
  }
  return models;
}

export async function readModel(project: string, name: string): Promise<(ModelSummary & { roundsDetail: ModelRound[]; log: string | null; finals: string[] }) | null> {
  if (!/^[a-z0-9][a-z0-9-]*$/.test(name)) return null;
  const summary = (await listModels(project)).find((m) => m.name === name);
  if (!summary) return null;
  const roundsDetail: ModelRound[] = [];
  for (const round of summary.rounds) {
    const dir = path.join(modelsBaseDir(project), name, "review", round);
    const files = await list(dir);
    const sheets = (await list(path.join(dir, "sheets")))
      .filter((n) => fileKind(n) === "image")
      .sort((a, b) => (a === "all.png" ? -1 : b === "all.png" ? 1 : a.localeCompare(b)))
      .map((n) => rel(project, name, "review", round, "sheets", n));
    roundsDetail.push({
      name: round,
      sheets,
      models: files.filter((n) => fileKind(n) === "model").map((n) => rel(project, name, "review", round, n)),
      logs: files.filter((n) => n.endsWith(".log")).map((n) => rel(project, name, "review", round, n)),
      reviewerPrompt: files.includes("reviewer.md") ? rel(project, name, "review", round, "reviewer.md") : null,
    });
  }
  let log: string | null = null;
  try {
    log = await fs.readFile(path.join(modelsBaseDir(project), name, `${name}_log.md`), "utf8");
  } catch {
    /* no log yet */
  }
  const finals = (await list(path.join(modelsBaseDir(project), name)))
    .filter((n) => fileKind(n) === "model")
    .map((n) => rel(project, name, n));
  return { ...summary, roundsDetail, log, finals };
}

/** Read detailed round info for a model's history tab, with stats and diffs. */
export async function readModelRounds(project: string, name: string): Promise<ModelRoundDetail[]> {
  if (!/^[a-z0-9][a-z0-9-]*$/.test(name)) return [];
  const summary = (await listModels(project)).find((m) => m.name === name);
  if (!summary) return [];

  const base = modelsBaseDir(project);
  const approval = await readJson<{ file: string; date: string; round: string; evidence: string }>(
    path.join(base, name, "approval.json"),
  );

  const roundsDetail: ModelRoundDetail[] = [];
  let prevStats: ModelRoundDetail["stats"] = null;

  // Process rounds in chronological order (b1, b2, ...) for diffs
  const sortedRounds = [...summary.rounds].sort((a, b) => roundNumber(a) - roundNumber(b));

  for (const round of sortedRounds) {
    const dir = path.join(base, name, "review", round);
    const files = await list(dir);
    const sheets = (await list(path.join(dir, "sheets")))
      .filter((n) => fileKind(n) === "image")
      .sort((a, b) => (a === "all.png" ? -1 : b === "all.png" ? 1 : a.localeCompare(b)))
      .map((n) => rel(project, name, "review", round, "sheets", n));
    const models = files.filter((n) => fileKind(n) === "model").map((n) => rel(project, name, "review", round, n));
    const logs = files.filter((n) => n.endsWith(".log")).map((n) => rel(project, name, "review", round, n));
    const reviewerPrompt = files.includes("reviewer.md") ? rel(project, name, "review", round, "reviewer.md") : null;

    // Get folder mtime as round date
    let date = "";
    try {
      const stat = await fs.stat(dir);
      date = stat.mtime.toISOString();
    } catch {
      date = new Date().toISOString();
    }

    // Compute stats from the GLB (first model file)
    let stats: ModelRoundDetail["stats"] = null;
    if (models[0]) {
      stats = await computeGlbStats(project, models[0]);
    }

    // Compute diff vs previous round
    let diff: ModelRoundDetail["diff"] = null;
    if (prevStats && stats) {
      diff = {
        triangles: stats.triangles - prevStats.triangles,
        trianglesPct: prevStats.triangles > 0 ? ((stats.triangles - prevStats.triangles) / prevStats.triangles) * 100 : 0,
        materials: stats.materials - prevStats.materials,
        bounds: {
          x: stats.bounds.x - prevStats.bounds.x,
          y: stats.bounds.y - prevStats.bounds.y,
          z: stats.bounds.z - prevStats.bounds.z,
        },
        textureSizes: {},
      };
      // Diff texture sizes (only keys present in both)
      for (const key of Object.keys(stats.textureSizes)) {
        if (prevStats.textureSizes[key] !== undefined) {
          diff.textureSizes[key] = stats.textureSizes[key] - prevStats.textureSizes[key];
        }
      }
    }

    roundsDetail.push({
      name: round,
      date,
      sheets,
      models,
      logs,
      reviewerPrompt,
      stats,
      diff,
      approved: approval?.round === round,
      evidence: approval?.round === round ? approval.evidence : null,
    });

    if (stats) prevStats = stats;
  }

  // Return in reverse chronological order (newest first) for UI
  return roundsDetail.reverse();
}

async function computeGlbStats(project: string, modelPath: string): Promise<ModelRoundDetail["stats"]> {
  // modelPath is like "source-assets/models/name/review/b1/name.glb"
  const absolute = path.join(repoRoot(project), modelPath);
  try {
    const buffer = await fs.readFile(absolute);
    return parseGlb(buffer);
  } catch {
    return null;
  }
}

function parseGlb(buffer: Buffer): ModelRoundDetail["stats"] {
  // Minimal GLB parsing - extract JSON chunk and count triangles, materials, bounds
  // GLB format: header (12 bytes) + chunks (each: 4 bytes length, 4 bytes type, data)
  const MAGIC = 0x46546C67; // "gltF"
  if (buffer.readUInt32LE(0) !== MAGIC) return null;

  let offset = 12; // skip header (magic, version, length)
  let jsonChunk: Buffer | null = null;
  let binChunk: Buffer | null = null;

  while (offset < buffer.length) {
    if (offset + 8 > buffer.length) break;
    const chunkLength = buffer.readUInt32LE(offset);
    const chunkType = buffer.readUInt32LE(offset + 4);
    const chunkData = buffer.subarray(offset + 8, offset + 8 + chunkLength);
    if (chunkType === 0x4E4F534A) { // "JSON"
      jsonChunk = chunkData;
    } else if (chunkType === 0x004E4942) { // "BIN\0"
      binChunk = chunkData;
    }
    offset += 8 + chunkLength;
  }

  if (!jsonChunk) return null;

  try {
    const gltf = JSON.parse(jsonChunk.toString("utf8"));

    // Count triangles: sum of primitive counts * 3 (or indices/3)
    let triangles = 0;
    if (gltf.meshes) {
      for (const mesh of gltf.meshes) {
        if (mesh.primitives) {
          for (const prim of mesh.primitives) {
            if (prim.indices !== undefined && gltf.accessors && gltf.bufferViews && binChunk) {
              const accessor = gltf.accessors[prim.indices];
              triangles += accessor.count / 3;
            } else if (prim.attributes.POSITION !== undefined && gltf.accessors) {
              const accessor = gltf.accessors[prim.attributes.POSITION];
              triangles += accessor.count / 3;
            }
          }
        }
      }
    }

    // Materials count
    const materials = gltf.materials?.length ?? 0;

    // Texture sizes: check images referenced by materials
    const textureSizes: Record<string, number> = {};
    if (gltf.materials && gltf.textures && gltf.images) {
      for (let i = 0; i < gltf.materials.length; i++) {
        const mat = gltf.materials[i];
        // Check pbrMetallicRoughness.baseColorTexture
        if (mat.pbrMetallicRoughness?.baseColorTexture?.index !== undefined) {
            const tex = gltf.textures[mat.pbrMetallicRoughness.baseColorTexture.index];
            if (tex.source !== undefined) {
              // Try to get dimensions from URI (if data URI or external)
              // For embedded images, we'd need to parse the bufferView
              textureSizes[`material_${i}_baseColor`] = 0; // placeholder
            }
        }
      }
    }

    // Bounds: compute from mesh primitives' min/max
    let bounds = { x: 0, y: 0, z: 0 };
    if (gltf.meshes && gltf.accessors) {
      let minX = Infinity, minY = Infinity, minZ = Infinity;
      let maxX = -Infinity, maxY = -Infinity, maxZ = -Infinity;
      let hasBounds = false;
      for (const mesh of gltf.meshes) {
        if (mesh.primitives) {
          for (const prim of mesh.primitives) {
            if (prim.attributes.POSITION !== undefined) {
              const accessor = gltf.accessors[prim.attributes.POSITION];
              if (accessor.min && accessor.max) {
                hasBounds = true;
                minX = Math.min(minX, accessor.min[0]);
                minY = Math.min(minY, accessor.min[1]);
                minZ = Math.min(minZ, accessor.min[2]);
                maxX = Math.max(maxX, accessor.max[0]);
                maxY = Math.max(maxY, accessor.max[1]);
                maxZ = Math.max(maxZ, accessor.max[2]);
              }
            }
          }
        }
      }
      if (hasBounds) {
        bounds = {
          x: maxX - minX,
          y: maxY - minY,
          z: maxZ - minZ,
        };
      }
    }

    // Vertex colors: check for COLOR_0 attribute
    let vertexColors = false;
    if (gltf.meshes) {
      for (const mesh of gltf.meshes) {
        if (mesh.primitives) {
          for (const prim of mesh.primitives) {
            if (prim.attributes.COLOR_0 !== undefined) {
              vertexColors = true;
            }
          }
        }
      }
    }

    // UV overlaps: can't compute without full UV data, return 0 as placeholder
    const uvOverlaps = 0;

    return { triangles, materials, textureSizes, bounds, vertexColors, uvOverlaps };
  } catch {
    return null;
  }
}
