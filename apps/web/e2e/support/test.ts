/**
 * What every spec starts from: a worker's own Apollo with an admin, a scripted model, and a
 * check that no page logged an error or got a server error.
 */
import { writeFileSync } from "node:fs"
import path from "node:path"

import { expect, request, test as base, type APIRequestContext, type Page } from "@playwright/test"

import { MODEL, startModelServer, type AgentStep, type Asked, type Step } from "./model-server"
import { AGENT, PYTHON, startApollo, type Engine } from "./server"

export { expect }
export type { AgentStep, Step }

export const ADMIN = { username: "admin", password: "correct horse battery" }

export type Project = { name: string; folder: string }

async function ok(response: Awaited<ReturnType<APIRequestContext["get"]>>) {
  if (!response.ok())
    throw new Error(`${response.url()} answered ${response.status()}: ${await response.text()}`)
  const text = await response.text()
  return text ? JSON.parse(text) : null
}

export type Apollo = Awaited<ReturnType<typeof setUp>>

async function setUp(godot: Engine) {
  const server = await startApollo({ godot })
  const model = await startModelServer()

  const signIn = await request.newContext({ baseURL: server.url })
  const session = await ok(await signIn.post("/api/auth/setup", { data: ADMIN }))
  const storage = path.join(server.root, "state.json")
  writeFileSync(storage, JSON.stringify(await signIn.storageState()))
  const api = await request.newContext({
    baseURL: server.url,
    storageState: storage,
    extraHTTPHeaders: { "X-CSRF-Token": session.csrf_token },
  })
  await signIn.dispose()
  await ok(await api.put("/api/onboarding", { data: { completed: true } }))

  const provider = await ok(
    await api.post("/api/ai/providers", {
      data: { kind: "openai-compatible", name: "Scripted", values: { base_url: `${model.url}/v1` } },
    })
  )
  const settings = await ok(await api.get("/api/settings/ai"))
  const scripted = { provider_id: provider.id as string, model: MODEL }
  await ok(await api.put("/api/settings/ai", { data: { ...settings, default_model: scripted } }))

  let games = 0
  const apollo = {
    ...server,
    api,
    storage,
    scripted,
    modelUrl: model.url,
    get: async (url: string) => ok(await api.get(url)),
    post: async (url: string, data?: unknown) => ok(await api.post(url, { data })),
    put: async (url: string, data?: unknown) => ok(await api.put(url, { data })),
    /** What the model does when a message holds `[[key]]`. */
    async script(key: string, steps: (Step | AgentStep)[]) {
      await fetch(`${model.url}/scripts`, { method: "POST", body: JSON.stringify({ key, steps }) })
    },
    async asked(key: string): Promise<Asked[]> {
      return (await fetch(`${model.url}/asked/${key}`)).json()
    },
    /** A new game project, opened. */
    async newGame(name = `Game${++games}`, engine = "godot"): Promise<Project> {
      await apollo.post("/api/studio/projects/new-game", { parent: server.games, name, engine })
      const listed = await apollo.get("/api/studio/projects")
      const folder = path.join(server.games, name)
      return { name: listed.active as string, folder }
    },
    /** The scripted outside agent, added once as an AI provider. */
    async agent(): Promise<string> {
      const found = (await apollo.get("/api/ai/providers")).find(
        (p: { name: string }) => p.name === "Scripted agent"
      )
      if (found) return found.id
      const made = await apollo.post("/api/ai/providers", {
        kind: "acp",
        name: "Scripted agent",
        values: { command: `"${PYTHON}" "${AGENT}" ${model.url}` },
      })
      return made.id
    },
    async close() {
      await api.dispose()
      await server.stop()
      await model.close()
    },
  }
  return apollo
}

export const test = base.extend<{ healthy: void }, { godot: Engine; apollo: Apollo }>({
  /** `test.use({ godot: "real" })` for specs that need the engine itself (headless). */
  godot: ["stand-in", { option: true, scope: "worker" }],
  apollo: [
    async ({ godot }, use) => {
      const apollo = await setUp(godot)
      await use(apollo)
      await apollo.close()
    },
    { scope: "worker", timeout: 120_000 },
  ],
  baseURL: async ({ apollo }, use) => use(apollo.url),
  storageState: async ({ apollo }, use) => use(apollo.storage),
  healthy: [
    async ({ context }, use, testInfo) => {
      const problems: string[] = []
      const watch = (page: Page) => {
        page.on("pageerror", (error) => problems.push(`${page.url()}: ${error.message}`))
        page.on("response", (response) => {
          if (response.status() >= 500) problems.push(`${response.status()} ${response.url()}`)
        })
      }
      context.pages().forEach(watch)
      context.on("page", watch)
      await use()
      if (testInfo.status === testInfo.expectedStatus)
        expect(problems, "page errors and server errors").toEqual([])
    },
    { auto: true },
  ],
})

/** Send a message in the chat that is open. */
export async function send(page: Page, text: string) {
  const box = page.getByRole("textbox", { name: "Message" })
  await box.fill(text)
  await page.getByRole("button", { name: "Send", exact: true }).click()
}

/** Press Approve on the card that waits, after checking it is for the expected tool. */
export async function approve(page: Page, tool: string) {
  const log = page.getByRole("log")
  // The call before may be slow (Blender building a model).
  await expect(log.getByText("Needs approval")).toBeVisible({ timeout: 60_000 })
  await expect(log).toContainText(tool)
  const button = log.getByRole("button", { name: "Approve", exact: true })
  const card = await button.elementHandle()
  await button.click()
  // The next call may ask at once: wait for this card to go, not for none to be left.
  await card!.waitForElementState("hidden")
}

/** Which project the server works on: what a tool call or a page without one gets. */
export async function activate(apollo: Apollo, project: Project) {
  await apollo.post(`/api/studio/projects/${project.name}/activate`)
}
