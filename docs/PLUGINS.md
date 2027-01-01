# Plugins

A plugin is a Git repository with a `plugin.json` at its root. An admin installs it in
Settings → Plugins from its address and a **tag or commit** (a branch moves, so it is refused).
A local repository's folder works as an address, for development.

So far a plugin can bring web code (pages, menu entries, slots and replaced pages) and server
code (routes, assistant tools and events). What else a manifest says, such as `engine` in an app
with the engine, is read by the app's own packages.

## `plugin.json`

```json
{
  "name": "hello",
  "title": "Hello",
  "version": "1.0.0",
  "description": "Says hello.",
  "sdk": 1,
  "requires": [
    { "name": "muse", "version": "1.2.0", "address": "https://github.com/owner/muse" }
  ],
  "web": { "script": "web/index.js", "replaces": ["/settings/users/"] },
  "server": { "package": "server" },
  "python": { "requirements": ["humanize==4.9.0"] },
  "licence": "MIT"
}
```

- `name`: lower-case letters, digits and dashes; the plugin's folder.
- `version`: `major.minor.patch`.
- `sdk`: the plugin SDK it is written against. The app has 1.
- `requires`: plugins it needs, of the same major version and at least this one. Those not
  installed are fetched from their `address`, at `ref` or else the tag `v<version>`, and listed
  with everything they need; one approval installs them all. Without an `address` it has to be
  installed first. Where no one version would do for all that need it, nothing is installed.
- `python.requirements`: packages its server or engine code imports, each at one version
  (`name==1.2.3`). See below.
- `licence`: shown before approval.
- `web.script`: a file of the plugin that the app runs in the browser.
- `web.replaces`: the built-in pages it takes the place of, each ending in `/`. The plugins page
  and the plugin page route cannot be taken.
- `server.package`: a folder of the plugin holding a Python package (see below).
- Other keys are allowed: each reader takes its own sections.

## Approval

The app shows what it fetched and installs it only when a signed-in admin approves those exact
files, by their hash. An access token is not enough. Changed files turn the plugin off until they
are approved again. A plugin may hold 5,000 files and 200 MB; links are kept as plain files.
Removing one is refused while another needs it, and keeps what it saved.

Files are in `<data>/plugins/<name>/`, and `<data>/plugins/<name>.json` records where they came
from and what was approved.

## Web code

A plugin ships one script and, if it likes, one stylesheet, built in advance. Write them as parts
of the app are written and build them with the template (or an app made from it):

```
my-plugin/
  plugin.json       "web": { "script": "web/index.js", "style": "web/index.css" }
  src/index.tsx
  src/styles.css    optional
```

```bash
pnpm build-plugin ../my-plugin   # writes web/index.js and web/index.css; commit them
```

[`examples/hello-plugin`](examples/hello-plugin) is a whole one.

```tsx
import { register } from "@workspace/plugin-sdk"
import { Card, CardContent } from "@workspace/ui/components/card"

const Hello = () => (
  <Card>
    <CardContent className="p-4">Hello</CardContent>
  </Card>
)

register("hello", (plugin) => {
  plugin.page("main", { title: "Hello", component: Hello }) // /p/?plugin=hello&page=main
  plugin.menu({ page: "main", title: "Hello" }) // `icon` and `adminOnly` are optional
  plugin.slot("dashboard", Hello) // also "header", "page.top", "page.bottom"
  plugin.replace("/settings/users/", Hello) // only if listed in `web.replaces`
  plugin.extend("editor.node.menu", { title: "Hello" }) // a point the app names, see below
})
```

- **Shared with the app**, not bundled: `react`, `react-dom`, `@workspace/plugin-sdk` and the
  `@workspace/ui/components` for badge, button, card, dialog, input, label, spinner, switch,
  table, tabs, textarea and toast. Other `@workspace` imports are refused. `lucide-react` icons
  and your own dependencies are bundled.
- `@workspace/plugin-sdk` also has `fetch` (the app's API, as the signed-in person),
  `useLanguage()` and `usePluginName()`.
- **Styles:** Tailwind classes work, with the app's colours, radius and fonts, in light and dark.
  Every rule is scoped to the plugin, so `.hidden` or `body` in one cannot restyle the app.
  Dialogs keep the plugin's styles; for a portal of your own, put
  `data-plugin={usePluginName()}` on what it draws.
- A class of yours also applies to app components you use, and can win over one of their
  responsive classes (`flex` over `sm:hidden`).
- `register` takes the manifest's `name`. If the function given to it throws, nothing of the
  plugin is registered. A component that throws takes only itself down.
- **Extension points:** `extend(point, item)` adds to a part of the app that the SDK knows nothing
  of, such as an app's own editor. That part names the point and says what an item is; an item for
  a point nothing reads does nothing. In the app, `usePluginExtensions(point)` lists them with
  their plugin; draw a plugin's component inside `PluginContained`, and catch what its functions
  throw.
- The server serves a file only while it is the one that was approved. A plugin loads after those
  it needs, and not at all without them.
- Installing and removing take effect at once in that tab; other tabs on their next reload.
- An approved plugin's code can do whatever the signed-in person can.

Without a build, a script can use the same things from `window.PluginSDK`
([`sdk.ts`](../packages/plugin-sdk/src/sdk.ts)).

Not yet: a plugin's own translations, and types for editors outside the template.

## Server code

`server.package` names a folder with an `__init__.py` that has `register(plugin)`:

```python
from prometheus.plugin_api import AdminUser, ServerPlugin


def register(plugin: ServerPlugin) -> None:
    @plugin.router.get("/greet")  # GET /api/plugins/hello/greet
    def greet() -> dict:
        return {"said": "hello"}

    @plugin.router.post("/reset")
    def reset(_user: AdminUser) -> None:
        (plugin.data_dir / "count").unlink(missing_ok=True)
```

- Every route needs a signed-in person, and every write their CSRF token (the web code's `fetch`
  sends it). Ask for more with `AdminUser`. Routes under `/files` and `/approve` are the app's.
- `plugin.data_dir` is the plugin's own folder for what it saves; removing the plugin keeps it.
- Import app things from `prometheus.plugin_api` only; the rest of the app may change. Import
  your own modules relatively (`from . import words`).
- It runs in the app's process with the app's rights. Only approved files are imported: each is
  checked as it is read. Code already loaded keeps running if files change, until a restart.
- It is loaded when installed or approved, and when the app starts, after the plugins it needs.
  No restart is needed. One that fails, or takes over 30 seconds, is skipped and the
  plugins page says why.
- For Python packages the app does not have, see [below](#python-packages).

### Tools

```python
    @plugin.tool
    def greetings() -> int:
        """How often someone was greeted."""
        return 3

    @plugin.tool(requires_approval=True)
    def forget_greetings() -> None:
        """Start counting again."""
```

The assistant, and agents that use the app over MCP, get the tool while the plugin is installed.
The docstring is what they read. **Say `requires_approval=True` for a tool that changes
anything**: the chat then asks first, and it is kept from agents that may only look. A tool may
take `ctx: RunContext[ToolContext]` first, for who is chatting. Its name must be free: a plugin
whose tool has a taken name does not load. Start names with the plugin's.

### Events

```python
    @plugin.on("user.*")
    def noted(event: Event) -> None:
        print(event.name, event.target, event.username)
```

Events are the audit log's actions (`user.create`, `plugins.install`, ...) and `job.succeeded`
or `job.failed`, whose target is the job's title. The pattern may use `*`. A listener runs
after the fact on the plugin's own thread, so it cannot stop anything; one that raises is logged.

Not yet: watching or stopping a tool call, slash commands and skills, background jobs, CLI
commands, websockets, routes without a sign-in, and database tables.

## Python packages

Approving a plugin downloads its `python.requirements`, from the package index, into
`<data>/plugin-packages/<name>/`; removing the plugin deletes them. `uv` installs them when it is
there, else `pip`.

- **Only built packages (wheels).** One that would have to be built is refused, because building
  runs its script.
- They are added after the app's own, so a plugin cannot replace one: ask for what the app does
  not have. Two plugins wanting different versions of one package get whichever loads first.
- The list is what is approved. The versions you pin are; what those depend on is chosen when
  installing, and the installed files are not checked against a hash as a plugin's own are.
