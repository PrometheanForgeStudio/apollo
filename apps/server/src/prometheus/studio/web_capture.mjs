// Runs a web game built with Vite in a browser window, saves a picture of it each time Apollo asks
// and hands it the input Apollo sends. It is passed to Node from outside the project, and takes
// Vite and Playwright from the game's own packages.
import { existsSync, readFileSync, rmSync } from "node:fs"
import { createRequire } from "node:module"
import path from "node:path"
import { setTimeout as sleep } from "node:timers/promises"
import { pathToFileURL } from "node:url"

const folder = path.resolve(process.argv[2])
const shots = process.env.APOLLO_SHOT_REQUEST
const inputs = process.env.APOLLO_INPUT_REQUEST
// The folder of an export, to serve that instead of the source, and where to save one picture
// unasked.
const built = process.argv[3]
const first = process.env.APOLLO_FIRST_SHOT
const size = { width: 1280, height: 720 }
const require = createRequire(path.join(folder, "package.json"))

function fail(message) {
  console.log(`ERROR: ${message}`)
  process.exit(1)
}

async function load(name) {
  let found
  try {
    found = require.resolve(name)
  } catch {
    fail(`The game has no ${name}: add it to devDependencies and install the packages.`)
  }
  const module = await import(pathToFileURL(found).href)
  return module.default ?? module
}

const vite = await load("vite")
const { chromium } = await load("playwright-core")

process.chdir(folder)
const serve = { host: "127.0.0.1", open: false }
const server = built
  ? await vite.preview({ root: folder, build: { outDir: built }, preview: serve })
  : await vite.createServer({ root: folder, clearScreen: false, server: serve })
if (!built) await server.listen()
const url = server.resolvedUrls.local[0]
console.log(`Serving ${url}`)

const headless = Boolean(process.env.APOLLO_HEADLESS)
const browser = await chromium
  .launch({ channel: "chrome", headless })
  .catch(() => chromium.launch({ headless }))
  .catch((error) => fail(`No browser to run the game in: ${error.message}`))
const page = await browser.newPage({ viewport: size })
page.on("console", (message) => {
  // The browser asks for an icon on its own: a game without one is not broken.
  if (message.location().url.endsWith("/favicon.ico")) return
  console.log(`${message.type() === "error" ? "ERROR: " : ""}${message.text()}`)
})
page.on("pageerror", (error) => console.log(`ERROR: ${error.stack ?? error}`))
// Closing the window ends the run, like closing a game.
const end = () => server.close().finally(() => process.exit(0))
page.on("close", end)
browser.on("disconnected", end)
await page.goto(url)
if (first)
  sleep(3000)
    .then(() => page.screenshot({ path: first }))
    .catch((error) => console.log(`ERROR: Apollo: ${error.message}`))

async function take(event) {
  const x = (event.x ?? 0) * size.width
  const y = (event.y ?? 0) * size.height
  const held = (event.seconds ?? 0) * 1000
  if (event.type === "wait") await sleep(held)
  else if (event.type === "move") await page.mouse.move(x, y)
  else if (event.type === "click")
    await page.mouse.click(x, y, { button: event.button, delay: 50 })
  else if (event.type === "key") {
    await page.keyboard.down(event.key)
    await sleep(held)
    await page.keyboard.up(event.key)
  } else console.log(`ERROR: Apollo: web games have no input ${event.type}`)
}

for (;;) {
  try {
    if (existsSync(shots)) {
      // Removed first, so each request is answered once.
      const target = readFileSync(shots, "utf-8").trim()
      rmSync(shots)
      await page.screenshot({ path: target })
    }
    if (existsSync(inputs)) {
      for (const event of JSON.parse(readFileSync(inputs, "utf-8")))
        await take(event)
      // Gone once everything has happened: that is how Apollo knows.
      rmSync(inputs)
    }
  } catch (error) {
    console.log(`ERROR: Apollo: ${error.message}`)
    rmSync(inputs, { force: true })
  }
  await sleep(100)
}
