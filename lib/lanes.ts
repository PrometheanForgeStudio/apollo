/**
 * Which commands are heavy: they load a diffusion model, Blender or the Unreal editor, so on the
 * 16 GB development Mac they run one at a time, in order. Everything else runs at once.
 */
const HEAVY: string[][] = [
  ["asset", "run"],
  ["asset", "resume"],
  ["asset", "prop"],
  ["asset", "character"],
  ["asset", "world"],
  ["asset", "batch"],
  ["image", "concept"],
  ["image", "texture"],
  ["image", "ui"],
  ["image", "reference"],
  ["image", "marketing"],
  ["image", "batch"],
  ["image", "import"],
  ["audio", "music"],
  ["audio", "stinger"],
  ["audio", "sfx"],
  ["audio", "ambience"],
  ["audio", "stem"],
  ["audio", "batch"],
  ["model", "build"],
  ["model", "review"],
  ["model", "check"],
  ["metahuman"],
  ["content", "polyhaven"],
  ["content", "repaint"],
  ["content", "picture"],
  ["validate", "unreal"],
  ["build", "compile"],
  ["build", "unreal_build"],
  ["build", "package"],
  ["test", "integration"],
  ["test", "gameplay"],
  ["test", "benchmark"],
  ["test", "playtest"],
  ["test", "stress"],
  ["blender"],
  ["vfx", "export"],
  ["optimize", "profile"],
];

export type Lane = "heavy" | "light";

export function laneOf(command: string[]): Lane {
  return HEAVY.some((prefix) => prefix.every((name, i) => command[i] === name)) ? "heavy" : "light";
}
