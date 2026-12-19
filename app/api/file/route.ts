import { createReadStream } from "node:fs";
import { stat } from "node:fs/promises";
import { Readable } from "node:stream";
import { connection } from "next/server";
import { resolveReadable } from "@/lib/server/paths";

function project(request: Request): string {
  const p = new URL(request.url).searchParams.get("project");
  return p && /^[a-z0-9][a-z0-9_-]*$/.test(p) ? p : "default";
}

const TYPES: Record<string, string> = {
  png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", webp: "image/webp", gif: "image/gif", svg: "image/svg+xml",
  glb: "model/gltf-binary", gltf: "model/gltf+json", bin: "application/octet-stream",
  wav: "audio/wav", mp3: "audio/mpeg", ogg: "audio/ogg", flac: "audio/flac",
  mp4: "video/mp4", webm: "video/webm", mov: "video/quicktime",
  json: "application/json", md: "text/plain; charset=utf-8", txt: "text/plain; charset=utf-8", log: "text/plain; charset=utf-8",
  py: "text/plain; charset=utf-8", csv: "text/plain; charset=utf-8",
};

/** A file from the readable folders, with byte ranges so audio and video can seek. */
export async function GET(request: Request) {
  await connection();
  const proj = project(request);
  const relative = new URL(request.url).searchParams.get("path") ?? "";
  const absolute = resolveReadable(proj, relative);
  if (!absolute) return new Response("Not readable", { status: 403 });
  const info = await stat(absolute).catch(() => null);
  if (!info?.isFile()) return new Response("Not found", { status: 404 });
  const ext = absolute.split(".").pop()!.toLowerCase();
  // SVG can carry script: send it as a download-safe type unless it is shown in an .
  const type = TYPES[ext] ?? "application/octet-stream";
  const headers: Record<string, string> = {
    "Content-Type": type,
    "Accept-Ranges": "bytes",
    "Cache-Control": "no-cache",
    "Last-Modified": info.mtime.toUTCString(),
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
  };
  const range = request.headers.get("range")?.match(/^bytes=(\d*)-(\d*)$/);
  if (range && (range[1] || range[2])) {
    let start = range[1] ? Number(range[1]) : info.size - Number(range[2]);
    let end = range[1] && range[2] ? Number(range[2]) : info.size - 1;
    start = Math.max(0, start);
    end = Math.min(end, info.size - 1);
    if (start > end) return new Response(null, { status: 416, headers: { "Content-Range": `bytes */${info.size}` } });
    headers["Content-Range"] = `bytes ${start}-${end}/${info.size}`;
    headers["Content-Length"] = String(end - start + 1);
    const body = Readable.toWeb(createReadStream(absolute, { start, end })) as ReadableStream;
    return new Response(body, { status: 206, headers });
  }
  headers["Content-Length"] = String(info.size);
  return new Response(Readable.toWeb(createReadStream(absolute)) as ReadableStream, { headers });
}
