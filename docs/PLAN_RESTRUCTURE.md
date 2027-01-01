# Plan: split Apollo into reusable projects

State on 2026-12-31, at `d8a4f3c`. **Accepted by the owner; phases 0 to 5a done (5a on 2027-01-01).** `hephaestus`, `muse` and `dionysus` were created on
2026-12-31, public and empty, set up like `apollo`.

## 1. Goal

- Anything another product could use lives outside Apollo, in its own project.
- The engine knows nothing about the web server or the UI.
- A second app, for making videos (YouTube) and movies, is planned. It is made from the template,
  the engine and the common project, without copying code. Its features are in
  `PLAN_VIDEO_APP.md`.
- Apollo keeps working the whole way: same library files, workflows and commands.

## 2. Where we start

| Part | Size (lines) | Note |
| --- | --- | --- |
| `packages/pipeline` | 84k Python | standard library only; runs as `python -m tools`, not installable |
| `apps/server` | 26k | template platform and Apollo's studio in one Python package, `prometheus` |
| `apps/web` | 35k | template screens and studio screens in one app |
| `packages/{ui,chat,assistant,viewer,i18n,api-client,…}` | — | shared with the template |

Already good, and kept:

- The server runs the engine as a separate process. That boundary is real.
- The server and web app have a feature registry (`features/`), so Apollo plugs into the template.
- Drift from the template is small: the server has 19 changed files (mostly the assistant), `ui` and
  `viewer` are identical, `assistant` and `chat` differ in 14 files.
- Providers, workflow nodes, CLI commands and components already have one registry each.

What blocks reuse:

| # | Problem | Principle broken |
| --- | --- | --- |
| 1 | `core/workflow` imports concrete validators, steps and providers (36 imports into `pipelines`) | dependency inversion |
| 2 | `engines.py` imports `pipelines.steps` inside functions to get round a cycle | dependency direction |
| 3 | Adding a model touches its provider, its `*_setup.py`, a component family, the component catalog and a hand-written list in `providers/registry.py` | open/closed, single responsibility |
| 4 | Generic machinery, media, 3D and game code share `tools.core` | single responsibility |
| 5 | The server reads `asset.json` itself and repeats constants such as the model kinds | one owner per format |
| 6 | `assistant` imports the types generated from the app's own API | dependency inversion |
| 7 | The flow editor's node card imports Apollo's gates, run view and file preview | dependency inversion |
| 8 | Large modules: `blender_agent.py` (1178 lines), `retarget.py` (1014), `autorig.py` (965), `guided_templates.py` (806), `ai-settings.tsx` (1209), `external.py` (789), `chat.py` (778) | single responsibility |

## 3. Target

**Decided by the owner, 2026-12-31: separate by logic, into a few projects**, not one repository
per package. Packages stay inside their project's workspace.

| Project | Repository | What belongs there | Test for "does it belong?" |
| --- | --- | --- | --- |
| `prometheus-shadcn` (template) | exists | web and backend platform, UI | would any app want it? |
| `hephaestus` (engine) | new | AI workflows: nodes, runs, model providers, downloads, flow editor | useful beyond creative work, but not in every app? |
| `muse` (common) | new | what Apollo and the video app share: media and 3D, the production studio | do both creative apps want it? |
| `apollo` | exists | games | is it about games? |
| `dionysus` (video app) | new | videos and films | is it about video? |

```
apollo    ──┐
            ├──►  muse  ──►  hephaestus  ──►  prometheus-shadcn
dionysus  ──┘
```

Arrows point only this way. The engine's Python core depends on nothing, the template included;
only its server and web adapters use the template.

The engine is separate from `muse` because a non-creative app could use AI workflows without
media, 3D or a production studio. If none ever does, merging the two later is easy.

### 3.1 `prometheus-shadcn`: any app

| Package | Holds | Comes from |
| --- | --- | --- |
| `ui`, `viewer`, `chat`, `i18n`, configs | as today | already there |
| `assistant` | chat UI, with its own generated types | already there |
| `api-client` | the fetch client and errors; each app generates its own schema | already there |
| `flow` (new) | the basic React Flow editor (§3.5) | Apollo's workflow editor |
| `app-shell` | sign-in, navigation, settings pages, dashboard, feature slots | `apps/web`, moved into a package |
| `platform`, `assistant`, `automation` (Python) | auth, database, settings, updates, feature registry; assistant, external agents, MCP; schedules and webhooks | `apps/server`, split into packages |

Apps keep receiving these through `create-app` and `update-app`, as now. Apollo's improvements to
them go back into the template first.

### 3.2 `hephaestus`: the engine

| Package | Holds | Depends on |
| --- | --- | --- |
| `engine-core` | node graph, compiler, subgraphs, custom node packs, pipeline runner, approvals, stage cache, background runs, run and version storage, provider contract and registry, licences and opt-in, hardware, processes, sandbox, downloads, CLI framework | standard library |
| `engine-server` | FastAPI routes for workflows, runs, providers and downloads | core, template |
| `flow-editor` (web) | the workflow editor built on `flow`: settings from the node schema, run state, approvals, subgraphs, with slots for node bodies | template `ui`, `flow` |

### 3.3 `muse`: common to Apollo and the video app

| Package | Holds | Depends on |
| --- | --- | --- |
| `media` | picture, audio and video models and nodes, diffusion | engine |
| `three-d` | mesh, rig and motion, Blender scripts, GLB, output formats, `kiln` | engine, media |
| `studio-server`, `studio-web` | project folders, asset library, reviews, notes, conversations, agent-drawn pages, task board, agent team, autopilot | engine, template |

The first two stay standard library only; model dependencies stay in the providers' own
environments.

The agent team and autopilot are tied to builds, Git branches and play runs today. The studio
defines two protocols that each app implements: **where an agent's work happens** (Apollo: a Git
branch of the game) and **how a result is checked** (Apollo: a play or engine run; video: a render
to watch).

### 3.4 What each app keeps

| Apollo | Video app |
| --- | --- |
| game repository and branches, builds, play and engine runs, game tools, Godot, Unity, Unreal and Roblox checks, game and guided game templates, market | script, storyboard, scenes and shots, timeline, final render, delivery formats, publishing to YouTube |

So that the video app works, nothing below Apollo may assume a game:

- Asset categories and export targets (today `--category prop --engine godot`) come from the app
  profile; an asset needs no game engine.
- The project format has a shared part and a part each app adds.
- A long film is many shots: the run store must resume and redo one shot without the rest.
  Whether today's runner is enough for that is not checked.

### 3.5 The node editor, split by layer

Decided by the owner, 2026-12-31: the basic React Flow parts go in the template, the specific ones
in the other projects. The template has no React Flow today.

| Project | Editor parts |
| --- | --- |
| template `flow` | canvas with pan, zoom and controls; node frame and typed ports, with the connection rules given by the app; edges, reroutes, groups, notes; undo and redo, copy and paste, shortcuts, node wheel and search; auto-layout; file drop, with the upload given by the app |
| `hephaestus` `flow-editor` | node settings drawn from the schema, running and progress, approvals, subgraphs, agent model choice, saving workflows |
| `muse` | node bodies for pictures, sound, video and 3D; asset versions |
| apps | their own node bodies and gates |

`flow` knows nothing of workflows: it takes node and port types as parameters. Apollo's workflow
editor and its pipeline view both move onto it. Several files that look basic (`group-box`,
`use-file-drop`, the picker) import workflow types today, so each is checked and freed of them as it
moves.

### 3.6 Plugins

Asked for by the owner, 2026-12-31: plugins add nodes, models, pages, menus, workflows and any
other function. **Everything above the template is a plugin**: `hephaestus`, `muse`, Apollo's games
part and `dionysus`'s video part are installed like any other. Installing one installs the plugins
it needs. The **Apollo and `dionysus` installers** are the template with their plugins already in:
one install, nothing to add by hand. There is no separate "built-in" kind of plugin. Today only
custom node packs (nodes) and `APOLLO_PLUGINS` (provider classes) do part of this.

**A plugin adds normal functionality** (decided by the owner): its pages are the app's pages, not
frames, and it uses the same registries and extension points as built-in features. The owner's own
projects and other people's plugins are written the same way.

**As flexible as Hermes and ComfyUI** (required by the owner). Built-in features get no private way
in: what one can do through a registry or slot, a plugin can do too. So a plugin can **add, extend,
replace and react**, not only add.

A plugin is one folder with a manifest. The design below is proposed, not yet tried.

| Where | A plugin can | Read by |
| --- | --- | --- |
| pages | add a page and place its menu entry; **replace** a built-in page (one plugin per page) | template |
| existing pages | put components into named slots: page top and bottom, toolbars, side panels, dashboard, settings | template |
| app shell | add menu and command entries, keyboard shortcuts, settings, translations, themes | template |
| node editor | add sidebar tabs, canvas and node menu entries, custom node bodies and widgets; react to nodes being defined, created, connected and run | template `flow`, `hephaestus` `flow-editor` |
| nodes and workflows | add node catalogs, custom node packs, workflows and templates; offer its own choices in existing ones | `hephaestus` |
| models | add providers with setup, downloads recipe and licence, listed on the Downloads tab | `hephaestus` |
| server | add routes under `/api/plugins/<name>/`, CLI commands, background jobs | template, `hephaestus` |
| agents and chat | add tools, slash commands, skills and agent-drawn components; watch or stop a tool call | template, `hephaestus` |
| events | react to runs, approvals, downloads and project changes | `hephaestus`, template |
| what an app or `muse` defines | asset kinds, output formats, delivery steps, asset viewers | that project |

- **One format, read in layers.** Each project reads its own sections and ignores the rest, so the
  engine stays usable without the template, and the arrows of §3 do not change.
- **Plugins build on plugins.** A manifest names the plugins it needs, with versions: games needs
  `muse`, which needs the engine. The app loads them in that order and says what is missing instead
  of loading half. So `muse`, games and video are plugins, and an app is a chosen set of them.
- **One way in.** A plugin is put into the template by an installer in advance, or from inside the
  running app. Installing with an installer approves what it ships.
- **Installing brings dependencies.** The app lists what will be added, with sizes and licences,
  asks once, and picks versions that fit all plugins or says why it cannot. Removing a plugin that
  others need is refused, and removing one keeps the person's data.
- **Each plugin owns its data.** Its database migrations and settings are its own, run when it is
  installed or updated.
- **The owner's plugins are the test.** `hephaestus`, `muse` and Apollo must work through the SDK
  alone. Loading web code into the built app is therefore needed for Apollo itself, so it is tried
  before anything depends on it.
- **Web code, as Hermes does it.** A plugin ships a JavaScript file built in advance. The app loads
  it while running and hands it an SDK with the app's own React, `ui` components, API client and
  the registration calls. No rebuild, no second copy of React.
- **Plugin addresses.** The web app is a static Next.js build, so plugin pages share one built-in
  route, `/p/?plugin=<name>&page=<id>`.
- **Loading tried, 2026-12-31**, with a throwaway loader in a copy of the template, on macOS in
  Chromium. A plugin compiled on its own (4.8 KB, the app's React) added a page and a menu entry,
  filled a dashboard slot, replaced a page, called the API as the signed-in user, and was added and
  removed while the server ran. A page that throws is contained. What the SDK must therefore do:
  - **Scope a plugin's CSS to the plugin.** Unscoped, one plugin's `.hidden` hid the app's sidebar.
  - **Carry the plugin's name into pop-ups**, which are drawn outside its wrapper and came out
    unstyled. Tried for the dialog's content only; the dialog's own classes and other pop-ups are not.
  - **Ship a theme-only stylesheet** for plugin builds: building against the app's stylesheet gave
    200 KB of the app's classes instead of 1.2 KB.
  - **Name replaced pages in the manifest**, so the built-in page does not flash, and stop waiting
    once the script has loaded or failed: a script that throws still counts as loaded.
  - Not tried: approval by file hash, a plugin's own translations and third-party libraries,
    settings and toolbar slots, two plugins replacing one page, the node editor, other browsers.
- **The SDK and hooks are a public interface.** They carry a version, a plugin states the one it
  needs, and a breaking change raises it.
- **Its own dependencies.** A plugin's Python packages go into its own environment where possible,
  as model providers' do now, so two plugins cannot break each other. A server route or an in-app
  hook that needs the app's process may not install packages into it without asking.
- **Off until approved.** Nothing from an installed plugin is loaded before a person approved those
  exact files (their hash), as node packs do now; a changed file asks again. A plugin that fails or
  hangs while loading is skipped, and the app still starts.
- **Safety.** An approved plugin runs with the app's rights, files included. Custom node packs keep
  running in their own process.
- **Rules that still hold:** licences and opt-in for models, ask before downloads, never run a
  downloaded install script by itself.

**Where the SDK lives** (no repository of its own): the app part (pages, slots, menus, server
registries) is a `plugin-sdk` package of the template, and the part for nodes, models and the editor
is one of `hephaestus`, built on it. `muse` and the apps add their extension points in their own
packages.

References: the plugin guides of Hermes Agent (dashboard plugins) and ComfyUI (custom nodes and
frontend extensions).

## 4. How SOLID is applied

Rules that a check can enforce, plus the fixes above. No rewrite of code that already obeys them.

| Principle | Rule here | Checked by |
| --- | --- | --- |
| Single responsibility | one concern per module; the large modules of §2 are split | review; a line-count warning |
| Open/closed | a model, node, output format or app feature is added by adding a folder: it registers itself, through entry points across packages | a test that adds a fake one |
| Liskov | every provider, engine and node passes one shared contract test | tests run over the registry |
| Interface segregation | a step gets only what it uses; split `Provider` or `Feature` only where implementers leave parts empty | review |
| Dependency inversion | lower packages define protocols, higher ones implement them; no imports upward, no cycles | `import-linter` (Python), ESLint boundaries (web) |

Each integration becomes one folder (provider, setup, downloads recipe, licence, runner script),
which fixes problem 3. The engine gets an **app profile** (name, data folder, environment prefix,
schema prefix) injected by the app, so `apollo.asset/1`, `APOLLO_*` and `~/apollo` stay exactly as
they are for Apollo.

### 3.7 Plugins at runtime, not dependencies

Decided by the owner, 2027-01-01: `hephaestus` and `muse` are **traditional plugins**, installed and
loaded while the app runs, neither Git submodules nor package dependencies. An experiment moved the
Runs page out into a plugin at its own address; what it needed is now in the template:

- the app's modules shared with plugin scripts by name, so a page is not bundled with a second copy;
- new addresses drawn by plugins, answered by the server and reached without a reload;
- `server.startup`: a plugin that is a whole part of the app (routes under `/api`, tools,
  lifespan), its packages imported by their own names; changing it takes a restart;
- `plugins` in `app.json`, installed on first start, and `serve --plugin <folder>` while writing one.

Database migrations of a plugin are not built: neither project has tables.

## 5. Order of work

Boundaries are made and proven inside the existing repositories first. Code moves out last, because
a change across repositories costs several pull requests and a release.

| Phase | Work | Done when |
| --- | --- | --- |
| 0. Safety net | snapshot the node catalog, CLI schema and OpenAPI; add boundary checks with today's violations listed; decision record; packaging trial (§6) | CI fails on a new violation or a changed snapshot |
| 1. Untangle the engine (**done**) | problems 1, 2 and 5; providers register themselves; the app profile | no engine module imports a higher project |
| 2. Split by project | engine, `muse` and game packages, in a workspace inside Apollo; rename `tools` to these installable packages, keeping `python -m tools` as a shim; one folder per model, with its setup and downloads recipe | each installs and tests with only its dependencies |
| 3. Platform packages | in the template: `prometheus` into the three packages; bring Apollo's assistant changes back first | template and Apollo both run on them |
| 4. Server adapter and studio | generic routes and run store into `engine-server`; then `studio-server` with the two protocols of §3.3 | Apollo's OpenAPI is unchanged |
| 5. Web packages | `app-shell`; `flow` in the template, then `flow-editor` on it with slots (problem 7); `studio-web`; assistant types (problem 6) | browser tests pass; the template draws the shell from packages |
| 5a. Plugins | the manifest, install and approval, and the loaders of §3.6; `APOLLO_PLUGINS` keeps working | an example plugin adds a node, a model, a workflow and a page, fills a slot, replaces a page and reacts to a run, installed into a running app with no app code changed |
| 6. Extract | create `hephaestus`, then `muse`, each by a squash-merged pull request (owner, 2027-01-01: history stays in Apollo); each a plugin (§3.7); tag releases; Apollo ships them | a clean checkout of each builds without its neighbours, and the app runs with them installed as plugins |
| 7. Proof | update `create-app` and `update-app`; create `dionysus` as a minimal video app | it is the template plus plugins: it makes a project, runs one video workflow and reviews the result, with no game package installed and no code copied |

Each phase is several small squash-merged pull requests; `main` stays releasable. Splitting the
large modules happens when its package is moved, not as one sweep.

## 6. Sharing code between projects

- Template packages are copied into each app and updated with `update-app`, as today.
- `hephaestus` and `muse` are plugins (§3.7), not package dependencies or submodules: an app
  names them in `app.json`, pinned by the hash of their files.
- **Tried (ADR 0013):** uv resolves workspace siblings from a Git tag. pnpm does not resolve
  `workspace:*` there, so the JavaScript packages of `hephaestus` and `muse` name template packages,
  and each other, as peer dependencies that the app provides. A Next.js build is not tried yet.
- While working on two projects at once, link them locally.

**With plugins (§3.6), by repository.** Each of `hephaestus`, `muse`, `apollo` and `dionysus`
releases its plugin, with a version and its web files built. `prometheus-shadcn` releases the base
app and the template's part of the SDK. The installers live in `apollo` and `dionysus` and name the
plugin versions they ship. While developing, a project depends on the others' SDK and packages by
Git tag, as above.

## 7. What must not change

Library files, workflow files and node ids, CLI commands, REST routes, environment variables, data
and engine folders, installed models. The snapshots of phase 0 and the existing tests (pipeline,
server, browser) hold this.

## 8. Risks

- Scripts are found by path (Blender scripts, `sandbox.py`, `skills/`, `config/project.json`, the
  Dockerfile, CI). Moving them must be done with package resources, and only a real run of a model
  proves a provider still works. Many models cannot be run on this Mac.
- Database migrations are one history today. With plugins each needs its own (§3.6), and existing
  Apollo databases have to carry over.
- `kiln` carries an MIT notice that has to travel with `three-d`; every new repository needs its
  licence and notices.
- `athena` has older copies of some shared packages. Moving it to the template's packages is separate work.

## 9. Open

Decided, 2027-01-01 (owner): a plugin is installed from a **Git address** at a tag or commit. A
local repository works as an address, for development. A list to pick from can be added on top later.
Phase 5 builds the slots and replaceable pages into the packages as it makes them.

Required status checks are set in each new repository once it has CI jobs.
