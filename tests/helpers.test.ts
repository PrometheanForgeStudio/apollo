import { describe, expect, it } from "vitest";
import { buildArgs, shellLine, splitWords } from "@/lib/argv";
import { mentionedFiles } from "@/lib/files";
import { laneOf } from "@/lib/lanes";
import { parseProgress } from "@/lib/progress";
import type { CliCommand, CliOption } from "@/lib/types";

const opt = (o: Partial<CliOption> & { dest: string }): CliOption => ({
  flag: `--${o.dest.replace(/_/g, "-")}`,
  positional: false,
  kind: "text",
  help: null,
  default: null,
  choices: null,
  required: false,
  nargs: null,
  metavar: null,
  integer: false,
  ...o,
});

const command: CliCommand = {
  name: "prop",
  path: ["asset", "prop"],
  help: null,
  description: null,
  options: [
    opt({ dest: "prompt", flag: null, positional: true, nargs: "?" }),
    opt({ dest: "name" }),
    opt({ dest: "hero", kind: "flag", default: false }),
    opt({ dest: "candidates", kind: "number", integer: true, default: 1 }),
    opt({ dest: "views", kind: "choice", choices: ["four", "front-back", "single"], default: "four" }),
    opt({ dest: "lens", kind: "number", nargs: 4 }),
    opt({ dest: "round", required: true }),
  ],
  children: [],
} as unknown as CliCommand;

describe("buildArgs", () => {
  it("builds the words after python -m tools, leaving out defaults", () => {
    expect(buildArgs(command, { prompt: "a brass lantern", name: "lantern_01", hero: true, candidates: "1", views: "four", round: "3" })).toEqual([
      "asset", "prop", "a brass lantern", "--name", "lantern_01", "--hero", "--round", "3",
    ]);
  });

  it("refuses what argparse would refuse", () => {
    expect(() => buildArgs(command, {})).toThrow("--round is required");
    expect(() => buildArgs(command, { round: "1", candidates: "2.5" })).toThrow("whole number");
    expect(() => buildArgs(command, { round: "1", views: "six" })).toThrow("one of");
    expect(() => buildArgs(command, { round: "1", lens: "1 2 3" })).toThrow("takes 4 values");
  });

  it("splits several values", () => {
    expect(buildArgs(command, { round: "1", lens: "0 0.1 0.2 0.05" })).toContain("0.05");
  });
});

it("splitWords keeps quoted phrases", () => {
  expect(splitWords(`a "b c" 'd e' f`)).toEqual(["a", "b c", "d e", "f"]);
});

it("shellLine quotes what the shell would split", () => {
  expect(shellLine(["image", "concept", "a temple", "--style", "steampunk_greek"])).toBe("python -m tools image concept 'a temple' --style steampunk_greek");
});

it("mentionedFiles finds repo files in text, also as absolute paths", () => {
  const text = "Wrote source-assets/generated/concepts/lamp_concept.png and `/Users/x/repo/docs/04-art/a.webp`. Not tools/x.png";
  expect(mentionedFiles(text)).toEqual(["source-assets/generated/concepts/lamp_concept.png", "docs/04-art/a.webp"]);
});

describe("parseProgress", () => {
  it("reads a tqdm bar", () => {
    const p = parseProgress("Pixal3D: 50%|█████     | 6/12 [01:00<01:00, 10.0s/it]");
    expect(p?.fraction).toBeCloseTo(0.5);
    expect(p?.remaining).toBe("01:00");
  });

  it("reads a step count", () => {
    expect(parseProgress("[2/4] Concepts for lamp")?.fraction).toBeCloseTo(0.5);
  });

  it("finds nothing in plain text", () => {
    expect(parseProgress("Loading the model")).toBeNull();
  });
});

it("heavy commands run one at a time", () => {
  expect(laneOf(["asset", "prop"])).toBe("heavy");
  expect(laneOf(["blender", "build"])).toBe("heavy");
  expect(laneOf(["model", "status"])).toBe("light");
  expect(laneOf(["image", "styles"])).toBe("light");
});
