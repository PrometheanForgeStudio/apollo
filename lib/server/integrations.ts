import "server-only";
import { execFile } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import { promisify } from "node:util";
import { RUNNERS } from "@/lib/runners";
import { repoRoot, sourceAssetsDir } from "./paths";

const run = promisify(execFile);
const HOME = os.homedir();

export interface Integration {
  id: string;
  name: string;
  role: string;
  state: "running" | "installed" | "missing";
  detail: string;
  /** A page to open or embed, when the tool has one and it is running. */
  url?: string;
  /** How to start it when it is not running. */
  start?: string;
  /** What agents use to drive it. */
  agentAccess?: string;
}

function portOpen(port: number, host = "127.0.0.1"): Promise<boolean> {
  const { promise, resolve } = Promise.withResolvers<boolean>();
  const socket = net.connect({ port, host });
  const done = (ok: boolean) => {
    socket.destroy();
    resolve(ok);
  };
  socket.setTimeout(400, () => done(false));
  socket.once("connect", () => done(true));
  socket.once("error", () => done(false));
  return promise;
}

async function version(cmd: string, args: string[]): Promise<string | null> {
  try {
    const { stdout } = await run(cmd, args, { timeout: 8000 });
    return stdout.split("\n")[0].trim();
  } catch {
    return null;
  }
}

async function processRunning(pattern: string): Promise<boolean> {
  try {
    await run("pgrep", ["-f", pattern]);
    return true;
  } catch {
    return false;
  }
}

/** Kiln Studio for this project's models: its server.json says where it listens. */
export function kilnServer(project = "default"): { url: string } | null {
  const file = path.join(sourceAssetsDir(project), "models", ".kiln-studio", "server.json");
  try {
    const info = JSON.parse(readFileSync(file, "utf8"));
    return typeof info.url === "string" ? { url: info.url.replace(/\/$/, "") } : null;
  } catch {
    return null;
  }
}

export interface KilnNote {
  id: string;
  text: string;
  status: string;
  variant?: string;
  created?: string;
  thread?: { by: string; text: string }[];
  /** Which Kiln entry the note is on: the model itself, or one of its builds ("b8"). */
  on: string;
}

interface KilnAsset {
  id: string;
  counts?: { open?: number };
  updated?: number;
}

/*
 * Kiln Studio lists files, not models: an approved model is "<name>" and each build is
 * "<name>/review/b<N>/<name>". A model's entries are those, without the LODs.
 */
function entriesOf(assets: KilnAsset[], name: string): KilnAsset[] {
  const build = new RegExp(`^${name.replace(/[-]/g, "\\-")}/review/b\\d+/${name.replace(/[-]/g, "\\-")}$`);
  return assets.filter((a) => a.id === name || build.test(a.id));
}

function buildOf(id: string): string {
  return id.match(/\/review\/(b\d+)\//)?.[1] ?? "final";
}

function newestEntry(entries: KilnAsset[]): KilnAsset | undefined {
  const n = (a: KilnAsset) => Number(buildOf(a.id).slice(1)) || 0;
  return [...entries].sort((a, b) => n(b) - n(a))[0];
}

async function kilnAssets(project: string): Promise<{ url: string; assets: KilnAsset[] } | null> {
  const kiln = kilnServer(project);
  if (!kiln) return null;
  try {
    const res = await fetch(`${kiln.url}/api/assets`, { signal: AbortSignal.timeout(2500) });
    if (!res.ok) return null;
    return { url: kiln.url, assets: (await res.json()).assets ?? [] };
  } catch {
    return null;
  }
}

const deepLink = (url: string, id: string) => `${url}/#${id.split("/").map(encodeURIComponent).join("/")}`;

/** The owner's notes on a model and all its builds in Kiln Studio, or null when Kiln is not running. */
export async function kilnNotes(project: string, name: string): Promise<{ notes: KilnNote[]; url: string } | null> {
  const kiln = await kilnAssets(project);
  if (!kiln) return null;
  const entries = entriesOf(kiln.assets, name);
  const notes: KilnNote[] = [];
  await Promise.all(
    entries.map(async (entry) => {
      try {
        const res = await fetch(`${kiln.url}/api/asset/${encodeURIComponent(entry.id)}`, { signal: AbortSignal.timeout(2500) });
        if (!res.ok) return;
        for (const note of (await res.json()).notes ?? []) notes.push({ ...note, on: buildOf(entry.id) });
      } catch {
        /* skip this entry */
      }
    }),
  );
  notes.sort((a, b) => (b.created ?? "").localeCompare(a.created ?? ""));
  const newest = newestEntry(entries);
  return { notes, url: newest ? deepLink(kiln.url, newest.id) : kiln.url };
}

/** Open notes and the Kiln Studio link for each model, by model name. Empty when Kiln is not running. */
export async function kilnSummary(project: string, names: string[]): Promise<Record<string, { open: number; url: string }>> {
  const kiln = await kilnAssets(project);
  if (!kiln) return {};
  const out: Record<string, { open: number; url: string }> = {};
  for (const name of names) {
    const entries = entriesOf(kiln.assets, name);
    const newest = newestEntry(entries);
    out[name] = {
      open: entries.reduce((n, a) => n + (a.counts?.open ?? 0), 0),
      url: newest ? deepLink(kiln.url, newest.id) : kiln.url,
    };
  }
  return out;
}

/** Local text-to-asset compilers by Lukas Golino. Apache-2.0, offline, no account. */
const TEXT_ART = [
  {
    id: "kiln3d",
    name: "KILN (kiln3d.dev)",
    role: "Stylised 3D models written as text, compiled to GLB",
    commands: ["kiln-gen"],
    envVar: "APOLLO_KILN3D",
    install: "pipx install kiln-gen",
    url: "https://kiln3d.dev/",
  },
  {
    id: "pagan",
    name: "PAGAN (pagan.top)",
    role: "Pixel-art sprites, tiles and voxel models written as text",
    commands: ["pagan-gen", "pagan"],
    envVar: "APOLLO_PAGAN",
    install: "pipx install pagan-gen",
    url: "https://pagan.top/",
  },
  {
    id: "segan",
    name: "SEGAN (segan.top)",
    role: "Synth sound effects and music written as text",
    commands: ["segan-gen", "segan"],
    envVar: "APOLLO_SEGAN",
    install: "pipx install segan-gen",
    url: "https://segan.top/",
  },
] as const;

let cached: { at: number; project: string; list: Integration[] } | null = null;

export async function integrations(project = "default", refresh = false): Promise<Integration[]> {
  if (!refresh && cached && cached.project === project && Date.now() - cached.at < 10_000) return cached.list;
  const kiln = kilnServer(project);
  const kilnPort = kiln ? Number(new URL(kiln.url).port) : 0;
  const [kilnUp, furnaceUp, spriteUp, unrealMcp, unrealProc, blender, ...agentVersions] = await Promise.all([
    kilnPort ? portOpen(kilnPort) : Promise.resolve(false),
    portOpen(8777),
    portOpen(7860),
    portOpen(8737),
    // Only an editor with this repository's project open blocks installs (other sessions run scratch copies).
    processRunning(`UnrealEditor.*${path.join(repoRoot(project), "unreal/game").replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`),
    version("blender", ["--version"]),
    ...RUNNERS.map((r) => version(r.binary, ["--version"])),
  ]);
  // KILN, PAGAN and SEGAN: local text-to-asset compilers (pip packages *-gen). The plain `kiln`
  // command may be another tool (instruktlabs/kiln), so KILN is found only as `kiln-gen`.
  const textArt = await Promise.all(
    TEXT_ART.map(async (t) => {
      const override = process.env[t.envVar];
      for (const cmd of override ? [override] : t.commands) {
        const v = await version(cmd, ["--version"]);
        if (v) return v;
      }
      return null;
    }),
  );
  const furnaceDir = process.env.APOLLO_ASSETFURNACE_DIR ?? path.join(HOME, "assetfurnace");
  const aceDir = process.env.APOLLO_ACESTEP_DIR ?? path.join(HOME, "ACE-Step-1.5");
  const mlx = path.join(HOME, ".venv/mlx315/bin");

  const list: Integration[] = [
    {
      id: "kiln",
      name: "Kiln Studio",
      role: "Review models, pin notes, compare builds, approve",
      state: kilnUp ? "running" : "installed",
      detail: kilnUp ? `Serving source-assets/models at ${kiln!.url}` : "Not running for this project",
      url: kilnUp ? kiln!.url : undefined,
      start: "/kiln studio (in Claude Code), from the repo",
      agentAccess: "blender-kiln MCP: notes, views, variations, finishes",
    },
    {
      id: "assetfurnace",
      name: "AssetFurnace",
      role: "Pixal3D picture-to-3D engine, finish, rig, skins",
      state: furnaceUp ? "running" : existsSync(/*turbopackIgnore: true*/ furnaceDir) ? "installed" : "missing",
      detail: furnaceUp ? "Viewer on port 8777" : existsSync(/*turbopackIgnore: true*/ furnaceDir) ? `Installed at ${furnaceDir}` : "Not found",
      url: furnaceUp ? "http://127.0.0.1:8777" : undefined,
      start: `${furnaceDir}/lab`,
      agentAccess: "assetfurnace MCP; `python -m tools asset` uses its engine",
    },
    {
      id: "unreal",
      name: "Unreal Editor 5.9",
      role: "The game. Installs go through the editor and need it closed",
      state: unrealMcp || unrealProc ? "running" : "installed",
      detail: unrealMcp
        ? "Open, MCP server on port 8737. Close it before installing assets"
        : unrealProc
          ? "Open on unreal/game, MCP server not answering. Close it before installing assets"
          : "Closed: installs can run",
      agentAccess: "unreal MCP (levels, Blueprints, materials, Fab)",
    },
    {
      id: "blender",
      name: "Blender",
      role: "Kiln builds, repairs, bakes, contact sheets",
      state: blender ? "installed" : "missing",
      detail: blender ?? "blender not on PATH",
      agentAccess: "`python -m tools model`, build-model skill",
    },
    {
      id: "flux",
      name: "FLUX.2 klein 4B (MLX)",
      role: "Concepts, side views, textures, UI pictures",
      state: existsSync(/*turbopackIgnore: true*/ mlx) ? "installed" : "missing",
      detail: existsSync(/*turbopackIgnore: true*/ mlx) ? `MLX venv at ${mlx}` : "MLX venv not found",
      agentAccess: "`python -m tools image`",
    },
    {
      id: "acestep",
      name: "ACE-Step 1.5",
      role: "Music and stingers",
      state: existsSync(/*turbopackIgnore: true*/ aceDir) ? "installed" : "missing",
      detail: existsSync(/*turbopackIgnore: true*/ aceDir) ? `Installed at ${aceDir}` : "Not found",
      agentAccess: "`python -m tools audio`",
    },
    {
      id: "ngensprite",
      name: "NgenSprite",
      role: "Pixel art and 2D sprites (icons, UI)",
      state: spriteUp ? "running" : "installed",
      detail: spriteUp ? "Serving on port 7860" : "Not running",
      url: spriteUp ? "http://127.0.0.1:7860" : undefined,
      start: "ngensprite serve",
      agentAccess: "ngensprite MCP",
    },
  ];
  TEXT_ART.forEach((t, i) => {
    const v = textArt[i];
    list.push({
      id: t.id,
      name: t.name,
      role: t.role,
      state: v ? "installed" : "missing",
      detail: v ?? `Not installed. ${t.install} (Python 3.11+). See ${t.url}`,
      agentAccess: `${t.commands[0]} mcp --project <folder>; pipeline provider "${t.id}"`,
    });
  });
  RUNNERS.forEach((r, i) => {
    const v = agentVersions[i] as string | null;
    list.push({
      id: `agent-${r.id}`,
      name: r.name,
      role: `Agent: ${r.summary}`,
      state: v ? "installed" : "missing",
      detail: v ?? `${r.binary} not on PATH`,
      agentAccess: "Runs in the Agents page, in this repository",
    });
  });
  cached = { at: Date.now(), project, list };
  return list;
}
