import fs from "node:fs/promises";
import path from "node:path";
import { connection } from "next/server";
import { fileKind } from "@/lib/files";
import { generatedDir } from "@/lib/server/paths";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

/** Files in generated output whose name starts with an asset's name: its concepts, raw meshes and sheets. */
export async function GET(request: Request) {
  await connection();
  const proj = project(request);
  const name = new URL(request.url).searchParams.get("name") ?? "";
  if (!/^[a-z0-9][a-z0-9_-]*$/i.test(name)) return Response.json({ error: "bad name" }, { status: 400 });
  const out: { path: string; kind: string; mtime: string; folder: string }[] = [];
  for (const folder of ["concepts", "models", "optimized", "images/concepts", "pictures"]) {
    const dir = path.join(generatedDir(proj), folder);
    const names = await fs.readdir(dir).catch(() => [] as string[]);
    for (const n of names) {
      if (!n.toLowerCase().startsWith(name.toLowerCase())) continue;
      const kind = fileKind(n);
      if (kind !== "image" && kind !== "model") continue;
      const stat = await fs.stat(path.join(dir, n)).catch(() => null);
      if (stat?.isFile()) out.push({ path: `source-assets/generated/${folder}/${n}`, kind, mtime: stat.mtime.toISOString(), folder });
    }
  }
  out.sort((a, b) => b.mtime.localeCompare(a.mtime));
  return Response.json(out);
}
