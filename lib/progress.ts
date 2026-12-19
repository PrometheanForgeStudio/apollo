/** How far a job has got, read from the end of its log. */
export interface Progress {
  /** 0–1, when the log shows a count or a percentage. */
  fraction: number | null;
  /** What the count is of, e.g. "Pixal3D 8/12". */
  label: string;
  /** Time left as the tool printed it, e.g. "02:31". */
  remaining: string | null;
}

const TQDM = /(?:^|[\r\n])([^\r\n|]{0,40}?):?\s*(\d{1,3})%\|[^|]*\|\s*(\d+)\/(\d+)\s*\[([\d:]+)<([\d:?]+)/g;
const STEP = /(?:^|[\s[(])(?:step|steps|stage|phase|job|view|round|build|frame|batch)?\s*\[?(\d{1,5})\s*(?:\/|of)\s*(\d{1,5})\]?/gi;

export function parseProgress(tail: string): Progress | null {
  const text = tail.replace(/\x1b\[[0-9;]*m/g, "");
  let last: Progress | null = null;
  for (const m of text.matchAll(TQDM)) {
    const done = Number(m[3]);
    const total = Number(m[4]);
    const label = (m[1] ?? "").trim().replace(/^[^\w]+/, "");
    last = { fraction: total ? done / total : Number(m[2]) / 100, label: `${label ? label + " " : ""}${done}/${total}`, remaining: m[6] === "?" ? null : m[6] };
  }
  if (last) return last;
  // Otherwise the last "n/m" count on the last lines (Pixal3D steps, batch jobs, PHASE [2/5]).
  const lines = text.split(/[\r\n]+/).filter(Boolean).slice(-12);
  for (let i = lines.length - 1; i >= 0; i--) {
    const matches = [...lines[i].matchAll(STEP)].filter((m) => Number(m[2]) > 1 && Number(m[1]) <= Number(m[2]));
    const m = matches.at(-1);
    if (m) {
      return { fraction: Number(m[1]) / Number(m[2]), label: lines[i].trim().slice(0, 80), remaining: null };
    }
  }
  return null;
}
