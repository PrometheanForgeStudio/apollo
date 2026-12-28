/**
 * A real agent and a real model fix a real bug in a Godot game, through Apollo's chat. Opt-in,
 * because it needs the network, an installed agent and a model, and its result can differ from
 * run to run:
 *
 *     E2E_REAL_AGENT=1 pnpm test:e2e real-agent
 *
 * The default is omp on Kilo's free model. `E2E_AGENT_COMMAND` picks another ACP agent. The agent
 * runs with your own home folder, where its settings and sign-in are.
 */
import { homedir } from "node:os"

import { TESTS, traps } from "../fixtures/traps"
import { read, write } from "../support/game"
import { find } from "../support/server"
import { expect, send, test } from "../support/test"

const COMMAND =
  process.env.E2E_AGENT_COMMAND ?? "omp --approval-mode=always-ask --model=kilo/kilo-auto/free acp"
const program = COMMAND.split(" ")[0]!

test.use({ godot: "real" })
test.skip(!process.env.E2E_REAL_AGENT, "set E2E_REAL_AGENT=1 to run a real model")
test.skip(process.platform === "win32", "the agent's command is started through env")

test("a real agent fixes a bug that the game's tests catch", async ({ page, apollo }) => {
  test.skip(!find(program, "E2E_AGENT_PROGRAM"), `${program} isn't installed`)
  test.skip(!find("godot", "APOLLO_GODOT"), "Godot isn't installed")
  test.setTimeout(900_000)
  const game = await apollo.newGame()
  write(game, "traps.gd", traps({ buggy: true }))
  write(game, "tests/run_tests.gd", TESTS)
  const agent = await apollo.post("/api/ai/providers", {
    kind: "acp",
    name: "Real agent",
    values: { command: `env "HOME=${homedir()}" ${COMMAND}` },
  })
  const chat = await apollo.post("/api/ai/conversations", { provider_id: agent.id, model: "default" })
  await page.goto(`/assistant/?chat=${chat.id}`)
  await expect(page.getByRole("combobox", { name: "Model: default" })).toBeVisible()
  await send(
    page,
    "In this Godot game a trap can be placed without the gold for it. Fix traps.gd so that " +
      "place() refuses then. Don't change the tests."
  )

  const approve = page.getByRole("log").getByRole("button", { name: "Approve", exact: true })
  await expect
    .poll(
      async () => {
        if (await approve.first().isVisible()) await approve.first().click().catch(() => {})
        return read(game, "traps.gd")
      },
      { timeout: 600_000, intervals: [2000] }
    )
    .not.toContain("if false")
  expect(read(game, "tests/run_tests.gd"), "the tests are as they were").toBe(TESTS)

  await page.goto("/play/")
  await page.getByRole("button", { name: "Run tests", exact: true }).click()
  const asks = page.getByRole("alertdialog").getByRole("button", { name: /^Run/ })
  const passed = page.getByText("Tests passed", { exact: true })
  await expect(asks.or(passed)).toBeVisible({ timeout: 90_000 })
  if (await asks.isVisible()) await asks.click()
  await expect(passed).toBeVisible({ timeout: 90_000 })
})
