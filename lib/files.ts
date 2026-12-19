/** What kind of file a path is, from its extension. Shared by server and browser. */
export type FileKind = "image" | "model" | "audio" | "video" | "markdown" | "json" | "text" | "other";

const KINDS: Record<string, FileKind> = {
  png: "image", jpg: "image", jpeg: "image", webp: "image", gif: "image", svg: "image",
  glb: "model", gltf: "model",
  wav: "audio", mp3: "audio", ogg: "audio", flac: "audio",
  mp4: "video", webm: "video", mov: "video",
  md: "markdown",
  json: "json",
  txt: "text", log: "text", py: "text", csv: "text", ink: "text", yaml: "text", yml: "text", ini: "text", sh: "text",
};

export function fileKind(name: string): FileKind {
  const ext = name.split(".").pop()?.toLowerCase() ?? "";
  return KINDS[ext] ?? "other";
}

export function fileUrl(relative: string): string {
  return `/api/file?path=${encodeURIComponent(relative)}`;
}

/** Repo-relative paths to previewable files mentioned in free text (agent replies, logs). */
export function mentionedFiles(text: string): string[] {
  const found = new Set<string>();
  const re = /(?:^|[\s`'"(\[])((?:\/[^\s`'"]*?\/)?(?:source-assets|docs|unreal\/game\/Saved\/Screenshots)\/[^\s`'")\]]+?\.(?:png|jpe?g|webp|gif|glb|gltf|wav|mp3|ogg|mp4|webm))(?=$|[\s`'")\],.:;])/gim;
  for (const match of text.matchAll(re)) {
    let p = match[1];
    const i = p.search(/(?:source-assets|docs|unreal\/game\/Saved\/Screenshots)\//);
    p = p.slice(i);
    found.add(p);
  }
  return [...found];
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB"];
  let value = bytes / 1024;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit++;
  }
  return `${value.toFixed(value < 10 ? 1 : 0)} ${units[unit]}`;
}
