import "server-only";
import fs from "node:fs/promises";
import path from "node:path";
import { repoRoot } from "./paths";

export const REGISTER = "docs/07-production/asset-register.md";

export interface RegisterRow {
  id: string;
  description: string;
  licence: string;
  location: string;
  status: string;
}

const strip = (cell: string) => cell.replace(/`/g, "").replace(/\*\*?/g, "").trim();

/** The rows of the asset register table. */
export async function registerRows(project = "default"): Promise<RegisterRow[]> {
  const text = await fs.readFile(path.join(repoRoot(project), REGISTER), "utf8").catch(() => "");
  const rows: RegisterRow[] = [];
  for (const line of text.split("\n")) {
    if (!line.startsWith("| ") || line.startsWith("|---") || line.startsWith("| Asset ID")) continue;
    const cells = line.slice(1, line.endsWith("|") ? -1 : undefined).split(" | ").map(strip);
    if (cells.length < 11) continue;
    rows.push({ id: cells[0], description: cells[1], licence: cells[4], location: cells[9], status: cells[10] });
  }
  return rows;
}

/** Rows that name a model's folder (source-assets/models/<name>/) or an asset name. */
export async function rowsFor(project: string, name: string): Promise<RegisterRow[]> {
  const folder = `models/${name}/`;
  const underscored = name.replace(/-/g, "_");
  return (await registerRows(project)).filter(
    (r) => r.location.includes(folder) || r.description.includes(folder) || r.location.includes(`${underscored}_`) || r.location.includes(`/${underscored}.`),
  );
}
