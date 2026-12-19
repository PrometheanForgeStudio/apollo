import { createReadStream } from "node:fs";
import { realpath, stat } from "node:fs/promises";
import path from "node:path";
import { Readable } from "node:stream";
import { ASSET_ID, projectOf, VERSION } from "@/lib/server/request";
import { libraryDir, libraryFile } from "@/lib/server/studio";

const TYPES: Record<string, string> = {
  glb: "model/gltf-binary", png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", webp: "image/webp",
  json: "application/json", md: "text/plain; charset=utf-8", log: "text/plain; charset=utf-8", txt: "text/plain; charset=utf-8",
  wav: "audio/wav", ogg: "audio/ogg",
};

/** One file of an asset version: GET /api/assets/<id>/file?version=v0001&path=stages/process/processed.glb */
export async function GET(request: Request, ctx: RouteContext<"/api/assets/[id]/file">) {
  const { id } = await ctx.params;
  const q = new URL(request.url).searchParams;
  const version = q.get("version") ?? "";
  const rel = q.get("path") ?? "";
  if (!ASSET_ID.test(id) || !VERSION.test(version) || !rel || rel.length > 512) return new Response("Bad request", { status: 400 });
  const project = projectOf(request);
  const file = await libraryFile(project, id, version, rel).catch(() => null);
  if (!file) return new Response("Not readable", { status: 403 });
  // Follow symlinks before serving, and refuse anything that resolves outside the library.
  const real = await realpath(file).catch(() => null);
  const root = await realpath(await libraryDir(project)).catch(() => null);
  if (!real || !root || !real.startsWith(root + path.sep)) return new Response("Not found", { status: 404 });
  const info = await stat(real).catch(() => null);
  if (!info?.isFile()) return new Response("Not found", { status: 404 });
  const ext = real.split(".").pop()!.toLowerCase();
  return new Response(Readable.toWeb(createReadStream(real)) as ReadableStream, {
    headers: {
      "Content-Type": TYPES[ext] ?? "application/octet-stream",
      "Content-Length": String(info.size),
      "Cache-Control": "no-cache",
      "X-Content-Type-Options": "nosniff",
      "Content-Security-Policy": "default-src 'none'; sandbox",
    },
  });
}
