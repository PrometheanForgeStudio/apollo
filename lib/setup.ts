import fs from "node:fs";
import os from "node:os";
import path from "node:path";

/** Validate a proposed game-repository root for the setup wizard. Pure over a
 *  string input plus a real filesystem: no Next, no network. */
export function validateRepoRoot(repoRoot: string): { ok: boolean; resolved?: string; error?: string } {
  const trimmed = (repoRoot ?? "").trim();
  if (!trimmed) return { ok: false, error: "repoRoot required" };
  let resolved: string;
  try {
    resolved = path.resolve(
      trimmed === "~" || trimmed.startsWith("~/") || trimmed.startsWith("~\\")
        ? os.homedir() + trimmed.slice(1)
        : trimmed,
    );
  } catch {
    return { ok: false, error: "invalid repository root path" };
  }
  let st: fs.Stats;
  try {
    st = fs.statSync(resolved);
  } catch {
    return { ok: false, error: `no such directory: ${resolved}` };
  }
  if (!st.isDirectory()) return { ok: false, error: `${resolved} is not a directory` };
  return { ok: true, resolved };
}
