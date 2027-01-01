/**
 * A real Apollo server on a throwaway home, data folder and port, with the built web app.
 *
 * Nothing of the person's reaches it: no APOLLO_* variables, no API keys, no home folder.
 */
import { execFileSync, spawn, type ChildProcess } from "node:child_process"
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs"
import { createServer } from "node:net"
import { tmpdir } from "node:os"
import path from "node:path"
import { fileURLToPath } from "node:url"

const HERE = path.dirname(fileURLToPath(import.meta.url))
export const REPO = path.resolve(HERE, "../../../..")
const FIXTURES = path.resolve(HERE, "../fixtures")
const WEB = path.join(REPO, "apps/web/out")
const windows = process.platform === "win32"

/** The Python of the server's environment (`cd apps/server && uv sync`). */
export const PYTHON = path.join(
  REPO,
  "apps/server/.venv",
  windows ? "Scripts/python.exe" : "bin/python"
)
/** The plugins, run from their checkouts (`python3 scripts/plugins.py`) so no test needs the
 * network. The engine first: muse needs it. */
const PLUGINS = [
  process.env.APOLLO_ENGINE || path.join(REPO, ".plugins/hephaestus"),
  process.env.APOLLO_MUSE || path.join(REPO, ".plugins/muse"),
]
export const AGENT = path.join(FIXTURES, "agent.py")

/** A program found on PATH, or in the variable Apollo itself reads. */
export function find(name: string, variable: string): string | null {
  if (process.env[variable]) return process.env[variable]!
  try {
    return execFileSync(windows ? "where" : "which", [name], { encoding: "utf-8" }).split("\n")[0]!.trim()
  } catch {
    return null
  }
}

async function freePort(): Promise<number> {
  return new Promise((resolve) => {
    const probe = createServer()
    probe.listen(0, "127.0.0.1", () => {
      const { port } = probe.address() as { port: number }
      probe.close(() => resolve(port))
    })
  })
}

export type Engine = "stand-in" | "real"

export async function startApollo({
  godot = "stand-in",
  settings = {},
}: { godot?: Engine; settings?: Record<string, string> } = {}) {
  for (const [needed, how] of [
    [path.join(WEB, "index.html"), "pnpm build"],
    [PYTHON, "cd apps/server && uv sync"],
    ...PLUGINS.map((at) => [path.join(at, "plugin.json"), "python3 scripts/plugins.py"] as const),
  ] as const)
    if (!existsSync(needed)) throw new Error(`${needed} is missing: run \`${how}\` first`)

  const root = mkdtempSync(path.join(tmpdir(), "apollo-e2e-"))
  const at = (name: string) => path.join(root, name)
  const [home, data, games, bin] = [at("home"), at("data"), at("games"), at("bin")]
  for (const dir of [home, data, games, bin]) mkdirSync(dir, { mode: 0o700 })
  writeFileSync(
    path.join(home, ".gitconfig"),
    "[user]\n\tname = E2E\n\temail = e2e@example.invalid\n[init]\n\tdefaultBranch = main\n"
  )

  // Next types NODE_ENV as required; the server does not read it.
  const env = {} as Record<string, string> & NodeJS.ProcessEnv
  for (const [key, value] of Object.entries(process.env))
    if (value !== undefined && !/^APOLLO_|_API_KEY$|_TOKEN$|^XDG_|^STUDIO_/.test(key)) env[key] = value

  // The stand-in is a script with a shebang, which Windows can't run.
  if (godot === "stand-in" && !windows) {
    const program = path.join(bin, "godot")
    writeFileSync(program, `#!${PYTHON}\n` + readFileSync(path.join(FIXTURES, "godot.py"), "utf-8"))
    chmodSync(program, 0o755)
    env.APOLLO_GODOT = program
    // A sandboxed run can't read the Python the stand-in needs.
    env.APOLLO_SANDBOX = "0"
  }

  const port = await freePort()
  const url = `http://127.0.0.1:${port}`
  let log = ""
  const server: ChildProcess = spawn(PYTHON, ["-m", "prometheus", "serve"], {
    cwd: path.join(REPO, "apps/server"),
    env: {
      ...env,
      HOME: home,
      USERPROFILE: home,
      APOLLO_DATA_DIR: data,
      APOLLO_WEB_DIR: WEB,
      APOLLO_PORT: String(port),
      PYTHONDONTWRITEBYTECODE: "1",
      APOLLO_BUNDLED_PLUGINS: "false",
      ...settings,
      // A test's own development plugins come on top of these.
      APOLLO_DEV_PLUGINS: [...PLUGINS, settings.APOLLO_DEV_PLUGINS].filter(Boolean).join(path.delimiter),
    },
    stdio: ["ignore", "pipe", "pipe"],
    detached: !windows,
  })
  server.stdout!.on("data", (chunk) => (log += chunk))
  server.stderr!.on("data", (chunk) => (log += chunk))

  const stop = async () => {
    if (server.exitCode === null) {
      const exited = new Promise((resolve) => server.once("exit", resolve))
      // The group, so runs and agents the server started go with it.
      if (windows) server.kill()
      else process.kill(-server.pid!, "SIGTERM")
      const force = setTimeout(() => !windows && process.kill(-server.pid!, "SIGKILL"), 10_000)
      await exited
      clearTimeout(force)
    }
    rmSync(root, { recursive: true, force: true, maxRetries: 3 })
  }

  for (let i = 0; ; i++) {
    try {
      if ((await fetch(`${url}/api/auth/status`)).ok) break
    } catch {
      // Not listening yet.
    }
    if (server.exitCode !== null || i > 300) {
      await stop()
      throw new Error(`Apollo didn't start:\n${log}`)
    }
    await new Promise((resolve) => setTimeout(resolve, 100))
  }

  return { url, root, home, data, games, stop, log: () => log }
}
