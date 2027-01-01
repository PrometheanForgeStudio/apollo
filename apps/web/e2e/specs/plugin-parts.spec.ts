/**
 * A plugin that is a part of the app: installed, then taken in by the restart button; and one
 * being written, run from its folder.
 */
import { execFileSync } from "node:child_process"
import fs from "node:fs"
import os from "node:os"
import path from "node:path"

import { startApollo } from "../support/server"
import { expect, test } from "../support/test"

/** A plugin whose code adds a route of the app's own. */
function write(folder: string, name: string) {
  const code = path.join(folder, "part")
  fs.mkdirSync(code, { recursive: true })
  fs.writeFileSync(
    path.join(folder, "plugin.json"),
    JSON.stringify({ name, title: "Part", version: "1.0.0", server: { package: "part", startup: true } })
  )
  fs.writeFileSync(
    path.join(code, "__init__.py"),
    `from fastapi import APIRouter
from prometheus.plugin_api import Feature

router = APIRouter()


@router.get("/${name}")
def here() -> str:
    return "here"


def register(plugin):
    plugin.feature = Feature(routers=(router,))
`
  )
}

test("a part of the app is taken in by a restart", async ({ page, apollo }) => {
  const plugin = path.join(apollo.home, "part")
  write(plugin, "part")
  const git = (...args: string[]) =>
    execFileSync("git", ["-C", plugin, "-c", "user.name=t", "-c", "user.email=t@example.com", ...args], {
      env: { ...process.env, HOME: apollo.home, USERPROFILE: apollo.home },
    })
  git("init", "--quiet")
  git("add", "-A")
  git("commit", "--quiet", "-m", "v1")
  git("tag", "v1")
  const plan = await apollo.post("/api/plugins/inspect", { address: plugin, ref: "v1" })
  await apollo.post("/api/plugins", { hash: plan.hash })

  try {
    expect((await apollo.api.get("/api/part")).status()).toBe(404)
    await page.goto("/settings/plugins/")
    await expect(page.getByText("Restart the app to apply").first()).toBeVisible()
    const reloaded = page.waitForEvent("load", { timeout: 60_000 })
    await page.getByRole("button", { name: "Restart now" }).click()
    await reloaded
    await expect(page.getByRole("button", { name: "Remove Part" })).toBeVisible()
    await expect(page.getByText("Restart the app to apply")).toHaveCount(0)
    expect(await apollo.get("/api/part")).toBe("here")
  } finally {
    await apollo.api.delete("/api/plugins/part")
  }
})

test("a plugin being written is run from its folder", async () => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "apollo-e2e-plugin-"))
  write(folder, "written")
  const app = await startApollo({ settings: { APOLLO_DEV_PLUGINS: folder } })
  try {
    // Sign-in comes before anything, the plugin's route too: it is there, and asks who you are.
    expect((await fetch(`${app.url}/api/written`)).status).toBe(401)
  } finally {
    await app.stop()
    fs.rmSync(folder, { recursive: true, force: true })
  }
})
