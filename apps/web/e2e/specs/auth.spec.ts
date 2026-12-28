/** First run, signing in and out, and what a person who isn't an admin gets. */
import { expect, test as base } from "@playwright/test"

import { startApollo } from "../support/server"
import { ADMIN } from "../support/test"

// A server nobody has set up yet, so not the shared one.
const test = base.extend<object, { fresh: string }>({
  fresh: [
    // eslint-disable-next-line no-empty-pattern
    async ({}, use) => {
      const apollo = await startApollo()
      await use(apollo.url)
      await apollo.stop()
    },
    { scope: "worker" },
  ],
  baseURL: async ({ fresh }, use) => use(fresh),
})

test.describe.configure({ mode: "serial" })

const PASSWORD = "another long password"

async function signIn(page: import("@playwright/test").Page, user = ADMIN) {
  await page.goto("/login/")
  await page.getByLabel("Username").fill(user.username)
  await page.getByLabel("Password", { exact: true }).fill(user.password)
  await page.getByRole("button", { name: "Sign in" }).click()
  await expect(page.getByRole("link", { name: "Overview" })).toBeVisible()
}

test("the first visitor creates the administrator and is shown the setup guide", async ({ page }) => {
  await page.goto("/")
  await expect(page).toHaveURL(/\/setup\/$/)
  await page.getByRole("button", { name: "Create account" }).click()
  await page.getByLabel("Username").fill(ADMIN.username)
  await page.getByLabel("Password", { exact: true }).fill(ADMIN.password)
  await page.getByLabel("Confirm password").fill("something else")
  await page.getByRole("button", { name: "Create account" }).click()
  await expect(page).toHaveURL(/\/setup\/$/)

  await page.getByLabel("Confirm password").fill(ADMIN.password)
  await page.getByRole("button", { name: "Create account" }).click()
  await expect(page).toHaveURL(/\/onboarding\/$/)
  await expect(page.getByText("Step 1 of 3")).toBeVisible()
  await page.getByRole("button", { name: "Next" }).click()
  await expect(page.getByText("Step 2 of 3")).toBeVisible()
  await page.getByRole("button", { name: "Skip setup" }).click()
  await expect(page).not.toHaveURL(/onboarding/)

  // Once done, the guide stays away and setup can't be run again.
  await page.goto("/")
  await expect(page.getByRole("heading", { name: "Overview" }).first()).toBeVisible()
  await expect(page).not.toHaveURL(/onboarding/)
  await page.goto("/setup/")
  await expect(page).not.toHaveURL(/\/setup\/$/)
})

test("a wrong password is refused and the right one signs in", async ({ page }) => {
  await page.goto("/")
  await expect(page).toHaveURL(/\/login\/$/)
  await page.getByLabel("Username").fill(ADMIN.username)
  await page.getByLabel("Password", { exact: true }).fill("not the password")
  await page.getByRole("button", { name: "Sign in" }).click()
  await expect(page.getByRole("alert").filter({ hasText: /./ }).first()).toBeVisible()
  await expect(page).toHaveURL(/\/login\/$/)

  await signIn(page)
  await page.reload()
  await expect(page.getByRole("link", { name: "Overview" })).toBeVisible()

  await page.goto("/settings/account/")
  await page.getByRole("button", { name: "Sign out" }).click()
  await expect(page).toHaveURL(/\/login\/$/)
  await page.goto("/assets/")
  await expect(page).toHaveURL(/\/login\/$/)
})

test("a user who isn't an admin gets none of the studio", async ({ page, browser }) => {
  await signIn(page)
  await page.goto("/settings/users/")
  await page.getByRole("button", { name: "Add user" }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Username").fill("alice")
  await dialog.getByLabel("Password", { exact: true }).fill(PASSWORD)
  const confirm = dialog.getByLabel("Confirm password")
  if (await confirm.count()) await confirm.fill(PASSWORD)
  await dialog.getByRole("button", { name: /^(Add user|Add|Create)$/ }).click()
  await expect(dialog).toBeHidden()
  await expect(page.getByRole("button", { name: "Remove alice" })).toBeVisible()

  const context = await browser.newContext()
  const hers = await context.newPage()
  await signIn(hers, { username: "alice", password: PASSWORD })
  for (const name of ["Design", "Play", "Assistant", "Assets", "Files", "Runs", "Reviews"])
    await expect(hers.getByRole("link", { name, exact: true })).toHaveCount(0)
  // Hiding links is not the guard: the server refuses too.
  for (const url of ["/api/studio/projects", "/api/studio/assets", "/api/users", "/api/ai/providers"])
    expect((await hers.request.get(url)).status(), url).toBe(403)
  await context.close()
})

test("a changed password replaces the old one", async ({ page }) => {
  await signIn(page)
  await page.goto("/settings/account/")
  await page.getByLabel("Current password").fill(ADMIN.password)
  await page.getByLabel("New password", { exact: true }).fill(PASSWORD)
  await page.getByLabel("Confirm new password").fill(PASSWORD)
  await page.getByRole("button", { name: "Change password" }).click()
  await expect(page.getByLabel("Current password")).toHaveValue("")

  await page.getByRole("button", { name: "Sign out" }).click()
  await expect(page).toHaveURL(/\/login\/$/)
  await signIn(page, { username: ADMIN.username, password: PASSWORD })
})
