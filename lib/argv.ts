import type { CliCommand, FormValues } from "@/lib/types";

/** Split a typed value into words, keeping "quoted phrases" together. */
export function splitWords(value: string): string[] {
  const words: string[] = [];
  const re = /"([^"]*)"|'([^']*)'|(\S+)/g;
  for (const m of value.matchAll(re)) words.push(m[1] ?? m[2] ?? m[3]);
  return words;
}

function multi(nargs: number | string | null): boolean {
  return nargs === "*" || nargs === "+" || (typeof nargs === "number" && nargs > 1);
}

/**
 * The arguments after `python -m tools` for a command and the values typed into its form.
 * Throws with a readable message when a required value is missing or a number is not one.
 */
export function buildArgs(command: CliCommand, values: FormValues): string[] {
  const positional: string[] = [];
  const optional: string[] = [];
  for (const opt of command.options) {
    const value = values[opt.dest];
    if (opt.kind === "flag") {
      const on = value === true;
      const def = opt.default === true;
      if (on !== def && opt.flag) optional.push(opt.flag);
      continue;
    }
    const text = typeof value === "string" ? value.trim() : "";
    if (!text) {
      if (opt.required) throw new Error(`${opt.flag ?? opt.dest} is required`);
      continue;
    }
    if (opt.default !== null && opt.default !== undefined && String(opt.default) === text && !opt.positional) continue;
    const words = multi(opt.nargs) || opt.kind === "list" ? splitWords(text) : [text];
    if (opt.kind === "number") {
      for (const w of words) {
        if (!Number.isFinite(Number(w))) throw new Error(`${opt.flag ?? opt.dest} must be a number, not "${w}"`);
        if (opt.integer && !Number.isInteger(Number(w))) throw new Error(`${opt.flag ?? opt.dest} must be a whole number`);
      }
    }
    if (typeof opt.nargs === "number" && words.length !== opt.nargs) {
      throw new Error(`${opt.flag ?? opt.dest} takes ${opt.nargs} values`);
    }
    if (opt.choices && !words.every((w) => opt.choices!.map(String).includes(w))) {
      throw new Error(`${opt.flag ?? opt.dest} must be one of ${opt.choices.join(", ")}`);
    }
    if (opt.positional) positional.push(...words);
    else if (opt.kind === "list") for (const w of words) optional.push(opt.flag!, w);
    else optional.push(opt.flag!, ...words);
  }
  return [...command.path, ...positional, ...optional];
}

/** How the command reads in a terminal, for showing and copying. */
export function shellLine(args: string[]): string {
  const quote = (a: string) => (/^[\w@%+=:,./-]+$/.test(a) ? a : `'${a.replace(/'/g, `'\\''`)}'`);
  return ["python", "-m", "tools", ...args].map((a, i) => (i < 3 ? a : quote(a))).join(" ");
}
