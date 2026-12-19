import "server-only";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import type { CliCommand } from "@/lib/types";
import { PYTHON, TOOLS_PYTHONPATH } from "./paths";

const run = promisify(execFile);

let cached: { at: number; tree: CliCommand } | null = null;

/** Every `python -m tools` command, read from the CLI itself (tools/lib/schema.py). */
export async function cliTree(refresh = false): Promise<CliCommand> {
  if (!refresh && cached && Date.now() - cached.at < 60_000) return cached.tree;
  const { stdout } = await run(PYTHON, ["-m", "tools.lib.schema"], { cwd: TOOLS_PYTHONPATH, maxBuffer: 16 * 1024 * 1024, env: { ...process.env, PYTHONPATH: TOOLS_PYTHONPATH } });
  const tree = JSON.parse(stdout) as CliCommand;
  cached = { at: Date.now(), tree };
  return tree;
}

export function findCommand(tree: CliCommand, path: string[]): CliCommand | null {
  let node: CliCommand | undefined = tree;
  for (const name of path) {
    node = node?.commands.find((c) => c.name === name);
    if (!node) return null;
  }
  return node && node.commands.length === 0 ? node : null;
}

/** Run a short read-only command (like `model status`) and return what it printed. */
export async function runQuick(args: string[]): Promise<{ ok: boolean; output: string }> {
  try {
    const { stdout, stderr } = await run(PYTHON, ["-m", "tools", ...args], { cwd: TOOLS_PYTHONPATH, maxBuffer: 8 * 1024 * 1024, env: { ...process.env, PYTHONPATH: TOOLS_PYTHONPATH } });
    return { ok: true, output: stdout + stderr };
  } catch (error) {
    const e = error as { stdout?: string; stderr?: string; message: string };
    return { ok: false, output: (e.stdout ?? "") + (e.stderr ?? e.message) };
  }
}

/** The command a list of words starts with (e.g. ["asset", "prop"] for `python -m tools asset prop "a lantern" --name x`), or null. */
export function commandOf(tree: CliCommand, args: string[]): CliCommand | null {
  let node = tree;
  for (const word of args) {
    const child = node.commands.find((c) => c.name === word);
    if (!child) break;
    node = child;
  }
  return node !== tree && node.commands.length === 0 ? node : null;
}
