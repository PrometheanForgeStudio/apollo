/**
 * The game the other specs build, run by real Godot (headless): a new Godot project from Apollo
 * opens, its GDScript runs, and what its tests print decides the result on the Play page.
 */
import { TESTS, traps } from "../fixtures/traps"
import { finished, write } from "../support/game"
import { find } from "../support/server"
import { expect, test } from "../support/test"

test.use({ godot: "real" })
test.skip(!find("godot", "APOLLO_GODOT"), "Godot isn't installed")

test("real Godot runs the game's tests and catches the bug", async ({ page, apollo }) => {
  test.setTimeout(240_000)
  const game = await apollo.newGame()
  write(game, "traps.gd", traps({ buggy: true }))
  write(game, "tests/run_tests.gd", TESTS)

  const run = async (result: string) => {
    await page.goto("/play/")
    await page.getByRole("button", { name: "Run tests", exact: true }).click()
    await expect(page.getByText(new RegExp(`^${result}`))).toBeVisible({ timeout: 90_000 })
    await finished(apollo)
  }
  await run("Tests failed · 1 error")
  await expect(page.getByLabel("Log")).toContainText(/APOLLO-CHECK \w{8} fail/)

  write(game, "traps.gd", traps())
  await run("Tests passed")
  await expect(page.getByLabel("Log")).not.toContainText(/APOLLO-CHECK \w{8} fail/)
})
