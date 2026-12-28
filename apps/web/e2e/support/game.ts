/** Helpers for the game folders the specs work on: files, Git and runs. */
import { execFileSync } from "node:child_process"
import { createHash } from "node:crypto"
import { mkdirSync, readFileSync, writeFileSync } from "node:fs"
import path from "node:path"

import { expect, type Apollo, type Project } from "./test"

export const read = (project: Project, file: string) =>
  readFileSync(path.join(project.folder, file), "utf-8")

export function write(project: Project, file: string, text: string) {
  const target = path.join(project.folder, file)
  mkdirSync(path.dirname(target), { recursive: true })
  writeFileSync(target, text)
}

export function git(apollo: Apollo, project: Project, ...args: string[]) {
  return execFileSync("git", ["-C", project.folder, ...args], {
    encoding: "utf-8",
    env: { ...process.env, HOME: apollo.home, USERPROFILE: apollo.home },
  }).trim()
}

export function commit(apollo: Apollo, project: Project, message: string) {
  git(apollo, project, "add", "-A")
  git(apollo, project, "commit", "-m", message)
}

/** An export preset for this machine, as Godot writes it, so its build can be played here. */
const [platform, built] =
  process.platform === "darwin"
    ? ["macOS", "game.app"]
    : process.platform === "win32"
      ? ["Windows Desktop", "game.exe"]
      : ["Linux", "game.x86_64"]
export const PRESET_NAME = platform
export const PRESET = `[preset.0]

name="${platform}"
platform="${platform}"
export_path="builds/${built}"

[preset.0.options]
`

/** The key a test prints to report on one acceptance criterion. */
export const checkKey = (criterion: string) =>
  createHash("sha256").update(criterion).digest("hex").slice(0, 8)

export const check = (criterion: string, result: "ok" | "fail") =>
  `APOLLO-CHECK ${checkKey(criterion)} ${result}\n`

/** Waits for the run on the server to end, and returns it. */
export async function finished(apollo: Apollo) {
  await expect.poll(async () => (await apollo.get("/api/studio/play")).busy).toBe(false)
  return apollo.get("/api/studio/play")
}

/** Waits until no pipeline run or command is queued or running. */
export async function runsFinished(apollo: Apollo) {
  await expect
    .poll(
      async () =>
        (await apollo.get("/api/studio/runs")).filter((run: { status: string }) =>
          ["queued", "running"].includes(run.status)
        ).length,
      { timeout: 120_000 }
    )
    .toBe(0)
}
