# Agent handoff

## 2027-01-02: one skill per job (branch `feat/skill-jobs`)

- `prometheus.assistant.skill_jobs`, copied from the template (`../worktrees/shadcn-skill-jobs`, same
  branch name): commit that first. Apollo's own `list_skills` applies it too.
- A choice can differ by project (`skill_jobs.set_scopes`, in `features/studio.py`); not by role.
- Proposals and comparisons may use an external agent (`external.ask_once`).

## 2027-01-02: Files and Reviews are muse's pages

- What a moved page needs from the app is passed in `studio-web/page-options`, set in
  `apps/web/lib/plugin-modules.ts` (Files' folders, what a download's approval shows).
- A plugin's menu entry comes after the app's own in its group, so Board (first of Build) needs an
  order before it can move.
- Anything Blender runs from a plugin must set `sys.dont_write_bytecode` before it imports its
  neighbours: a cache in an installed plugin turns the plugin off (muse has a test for it).
- A development plugin (`APOLLO_MUSE`) is copied at start, so the browser tests see an unreleased one.

## 2027-01-02: plugins add their menu entries

- `muse` v0.4.0 (pinned) adds the Runs entry; Apollo's own is gone. A page that moves takes its menu
  entry with it (`plugin.menu`, `area` for the Activity group; template prometheus-shadcn#68).

## 2027-01-01: catalogs, UniRig and Blender MCP after muse moved out

- The `muse` halves are released as v0.3.0 (muse#4, #2, #3), which `app.json` pins.
- Apollo halves: #34, #35, #37. The template half is prometheus-shadcn#66, merged; `.template.json`
  is not moved yet (`update-app`).
- UniRig has never run on an NVIDIA card; Blender MCP has had no live session.

## 2027-01-01: web code moves into the plugins (owner's decision)

- First page done: `/runs/` is drawn by `muse` v0.2.0 (`src/index.tsx` there, built `web/` committed).
- For the next page: share what it imports in `apps/web/lib/plugin-modules.ts`; move the page into
  `muse/src/`, list the modules in its `web.shared` and the address in `web.replaces`; build with
  `pnpm check-plugin <muse checkout>` (types) and `pnpm build-plugin <muse checkout>`; tag `muse`; pin it here (use the template's `pin-plugin`:
  Apollo's copy of it is older and gives a wrong hash for a plugin that needs another) and remove
  Apollo's page. `APOLLO_MUSE=<checkout>` tries it before tagging.
- `studio-web` moves to `muse` after the last page. Translations are still Apollo's.
- Apollo has not taken the template's latest changes (`update-app`).


## 2027-01-01: where the restructure stands

- Done and merged: `hephaestus` and `muse` are plugins Apollo ships (#31, #33); `create-app --plugin`
  in the template (prometheus-shadcn #67). Apollo has not taken #67 yet (`update-app`).
- Open: the web code of both plugins is still in Apollo (`packages/flow-editor`, `packages/studio-web`,
  studio pages, about 23,000 lines). The Runs page needs `studio-web`, the run view and the app's
  translations, so a plugin page cannot move alone: either the app shares `studio-web` with plugin
  scripts (`web.shared`) until it moves too, or web code stays in packages. Owner to decide.
- Then: `dionysus` (needs the studio pages, and its own `host.configure` for both plugins), and
  Apollo's games part as a plugin with installers (owner's decision).
- Small: `muse` still names Apollo in places; `muse_studio` lost its boundary test in the move; the
  skill-folder change is not in the template.
- Server tests now have their own home. Something still touches the `~/apollo/engines` folder's
  time during a run; no file was seen to stay.

## 2027-01-01: muse is a plugin (branch `feat/muse-plugin`)

- `packages/muse` and `packages/studio-server` are gone: they are the `muse` plugin (v0.1.0), which
  needs `hephaestus` (now pinned at v0.1.1).
- `scripts/plugins.py` replaces `scripts/engine.py` (checkouts in `.plugins/`), and
  `prometheus/plugin_checkouts.py` replaces `engine_checkout.py`.
- Web code of both plugins is still here (`packages/flow-editor`, `packages/studio-web`, studio pages).
- Next: `create-app`, `update-app` and `dionysus`.

## 2027-01-01: the engine is a plugin (branch `feat/engine-plugin`)

- `packages/hephaestus` and `packages/engine-server` are gone: they are the `hephaestus` plugin
  (v0.1.0), pinned in `app.json` and installed on first start.
- `scripts/engine.py` clones the pinned tag into `.engine/` (git-ignored). `prometheus/engine_checkout.py`
  puts it on the path only when no plugin has brought the engine. Server tests, muse tests and CI use
  it; browser tests run it as a development plugin. `APOLLO_ENGINE=<folder>` points at your own.
- To change the engine: a pull request in its repository, a new tag, then the pin
  (`apollo pin-plugin <address> <ref>` prints it).
- Next: `muse`, then `create-app`, `update-app` and `dionysus`. The workflow editor's web side is
  still in `packages/flow-editor`.

## 2027-01-01: catalogs, UniRig, Blender MCP (pull requests)

- `feat/catalog` (worktree `apollo-catalog-plan`): the catalogs (`docs/CATALOG.md`), with the
  template's server and web changes copied in from `../worktrees/shadcn-catalog` (`feat/catalog`).
  Merge prometheus-shadcn#66 first; then `update-app`, so `.template.json` moves with it.
- `feat/unirig` (worktree `apollo-unirig`): UniRig rigging. Needs an NVIDIA Linux machine to prove.
- `feat/blender-mcp` (worktree `apollo-blender-mcp`): ADR 0014. No live session yet.
- What is and is not built: `docs/PLAN_CATALOG.md`, top.
- The three branches all touch `CHANGELOG.md`; the last two also `tools/_moved.py`.

## 2027-01-01: restructure, traditional plugins in place

Branch `feat/restructure-finish`: `update-app` to template `6590451` (plugins draw new pages, are
parts of the app, ship with it; `before_tool`; plugin translations). The example engine plugin has a
web side and an e2e spec. Decided: `hephaestus` and `muse` become plugins loaded at runtime
(`docs/PLAN_RESTRUCTURE.md` §3.7). Next: move `hephaestus` out, then `muse`, then `create-app`,
`update-app` and `dionysus`.

## 2027-01-01: open edges after a mesh rebuild

- Fixed: decimating the rebuilt skin could flatten a tiny loose piece, and `validate()` then left a
  lone triangle (`rebuild._tidy`, test `muse/tests/test_rebuild.py`).
- Open: after reloading an exported GLB and welding by position, a crate and a racer show 2 open
  edges and a few edges with 3+ faces. Cause not checked.
- Quads were tried and dropped: on two real Pixal3D meshes QuadriFlow cut off parts (up to 6 cm on
  an 0.87 m crate), and QuadWild (ReQuad 0.11.3) could not get near a 20k-triangle budget.

## 2027-01-02: catalog work, what is left

Merged: the catalogs, UniRig, Blender MCP, one skill per job (#44) and actions (#46). To do, none
of it started:

- **Actions** (`studio/actions.py`, `create_action`, PLAN_CATALOG §7): a palette node per action;
  several outputs of one kind; script-only actions with no agent; marking an action untested after
  its skill changed. A run whose agent wrote no file of the kind asked for completes with no result
  (needs a muse change). Only a JSON output has been run with a real agent, not a picture or model.
- **Never proven:** UniRig on an NVIDIA card; Blender Kiln beyond a plain cube; the per-project
  selector and Compare button of Settings → Catalog in a browser; the skill-job translations, by a
  native speaker.
- **Template:** `.template.json` has not moved past prometheus-shadcn#66, so `update-app` has not
  taken #69.
- **#45** (hephaestus 0.2.0, muse 0.7.0, `server/` and `web/`) conflicts with main since #44 and
  #46. It belongs to another session.

## 2027-01-02: actions (branch `feat/skill-actions`)

An action is a skill with a form: `studio/actions.py` builds the workflow `action-<name>` (string
and file nodes into one `agent.run`), the chat tool `create_action` saves it after approval, and
Quick tasks lists those workflows with the guided form. No muse or hephaestus change. Open: see
PLAN_CATALOG §7. Tried once with omp on Kilo free: it made a valid action through `create_action`;
another action was then run with that model and its JSON file became the version's main file.

## 2027-01-01: skills grouped by source (branch `refactor/skills-by-source`)

`packages/pipeline/skills/` has `apollo/`, `blender-kiln/` and `gamedev/`, each with its skills and
the last two with their licence notice. `knowledge.skill_folders` also looks one level down in the
app's roots, not in the admin's. That is a template file (`packages/assistant`): port back.

## 2027-01-01: restructure, phase 5a, plugins, node editor additions

Branch `feat/editor-plugin-extensions`: plugin web code adds node menu entries, toolbar buttons,
node bodies, setting fields and event listeners to the workflow editor (`docs/PLUGIN_SDK.md`,
"In the workflow editor"). `flow-editor` declares them (`src/extensions.ts`, `EditorHost.extensions`)
and knows nothing of plugins; `apps/web/components/studio/editor-extensions.tsx` fills them from
the template's extension points. Still to do in 5a: plugin translations, watching tool calls; then
phases 6 and 7.

## 2027-01-01: restructure, phase 5a, plugins, node editor additions (template part)

In the template (branch `feat/plugin-extensions`): a plugin's web code can `extend(point, item)`, and
the app reads a point with `usePluginExtensions` and draws inside `PluginContained`. Next, after
`update-app`: `flow-editor` takes node menu and toolbar entries, node bodies and setting widgets,
and node events, handed to it by `components/studio/editor-host.ts` so it does not depend on the
SDK. Sidebar tabs wait: the editor has no sidebar of its own yet (check before adding).

## 2027-01-01: restructure, phase 5a, Apollo takes plugin requirements

Branch `chore/template-plugin-requirements`: `update-app` to template `2fc1cac` (no conflicts), and
the engine puts an approved plugin's `<data>/plugin-packages/<name>` on its path. Still to do in 5a:
node editor additions, plugin translations, watching tool calls; then phases 6 and 7.

## 2027-01-01: restructure, phase 5a, plugins, what they need

In the template (branch `feat/plugin-requirements`): installing a plugin also fetches the plugins it
requires (each with an address) and installs its exact-pinned Python packages, wheels only, into
`<data>/plugin-packages/<name>`, under one approval. The dialog names licences, packages and parts
such as `engine`. The container image now has `git` and `uv` (plugins could not be installed in it
before). Apollo still needs the template update, and `hephaestus/app_plugins.py` must add the
plugin's packages folder to `sys.path` before importing its models. Still to do in 5a: node editor
additions, plugin translations, watching tool calls.

## 2027-01-01: restructure, phase 5a, plugins, the engine part

Branch `feat/plugin-engine`: a plugin's `engine` section adds node packs, model providers with
their Downloads rows, and workflow templates (`docs/PLUGIN_SDK.md` §0, example in
`docs/examples/engine-plugin`). The engine reads approved plugins itself
(`hephaestus/app_plugins.py`), from `APOLLO_PLUGIN_DIR`, which the studio sets. Ended runs are
`run.*` events. Still to do in 5a: a plugin's node editor additions, installing what a plugin
needs and its Python packages, plugin translations, watching tool calls. The approval dialog
does not yet say that a plugin has engine code (a template change).

## 2027-01-01: restructure, phase 5a, Apollo takes the plugin work

Branch `chore/template-plugins`: `update-app` to template `b8648e2`. Apollo now has Settings →
Plugins and everything in `docs/PLUGINS.md` (web code, styles, server routes, tools, events),
checked with `docs/examples/hello-plugin` in a running Apollo. Only package and script lists
conflicted. Apollo's own pages have no slots beyond the app shell's and the overview's. Still to
do in 5a: the engine part (nodes, models, workflows, run events), installing what a plugin needs
and its Python packages, plugin translations, watching tool calls.

## 2027-01-01: restructure, phase 5a, plugins, tools and events

In the template (branch `feat/plugin-tools`): a plugin's `register` can give the assistant tools
(`plugin.tool`) and react to events (`plugin.on`): audit log actions and finished jobs. Server
parts now load when the app starts. Still to do: watching or stopping a tool call, slash
commands and skills, jobs, CLI commands, database tables; the engine part (nodes, models,
workflows, run events); installing requirements and Python packages; plugin translations; Apollo
taking the template update (its run and project events go to plugins through the audit log or
`prometheus.events.emit`).

## 2027-01-01: restructure, phase 5a, plugins, server routes

In the template (branch `feat/plugin-server`): a plugin's `server.package` with
`register(plugin)` adds routes under `/api/plugins/<name>/`, signed-in only, with no restart.
Plugins import app things from `prometheus.plugin_api`; only approved files are imported
(`prometheus/plugin_host.py`). Still to do: tools and events; jobs, CLI commands, database
tables; the engine part; installing requirements and Python packages; plugin translations;
Apollo taking the template update.

## 2027-01-01: restructure, phase 5a, plugins, CSS and build kit

In the template (branch `feat/plugin-build`): `pnpm build-plugin <folder>` builds a plugin's
`src/index.tsx` and `src/styles.css` into `web/`, sharing the app's React and `ui` components.
Its CSS is scoped to the plugin, dialogs included, and built against `ui`'s new `theme.css`. The
manifest's `web.style` is loaded with the script. Example: `docs/examples/hello-plugin`. Still to
do: plugin translations; server routes, tools and events; the engine part; installing
requirements and Python packages; Apollo taking the template update.

## 2027-01-01: restructure, phase 5a, plugins, web code

In the template (branch `feat/plugin-web`): an approved plugin's script is loaded in the app and
can add pages (`/p/?plugin=&page=`) and menu entries, fill the slots `page.top`, `page.bottom`,
`header` and `dashboard`, and replace a built-in page. New package `plugin-sdk`; format in the
template's `docs/PLUGINS.md`. Still to do: a plugin's own CSS (scoped, with pop-ups and a
theme-only stylesheet), translations and build kit; server routes, tools and events; the engine
part; installing requirements and Python packages; an example plugin; Apollo taking the template
update. Apollo's own pages need the slots added when it does.

## 2027-01-01: restructure, phase 5a, plugins, first part

- Plugins are installed from a Git address at a tag or commit (owner's decision; plan §9).
- The first part is in the template (`prometheus.plugins`, Settings → Plugins, `docs/PLUGINS.md`
  there): fetch, read, approve by hash, remove. Nothing of a plugin is loaded yet.
- Still to do in 5a: load web code (pages, slots, menus), server routes, tools and events, the
  engine's part (nodes, models, workflows), installing what a plugin needs, Python packages, an
  example plugin, and Apollo taking the template update.

## 2027-01-01: restructure, phase 5, studio web, chat and the page link

- `packages/studio-web` now holds what the studio adds to the chat (`chat/`: the versions a reply
  made, the files the agent draws, `@` workflows and assets, the link to a waiting step's chat) and
  the link that lets agents see and drive a tab (`page/`).
- `configureStudio`'s prefix now names the browser keys (`storageKey`); Apollo's are unchanged.
- The app passes in its name and what an empty chat offers. The Design page (the game's design
  document, `prometheus/studio/design.py`) and starting a task on a branch stay in the app.
- Not moved, and not named in the plan: the live preview panel, phone preview, the notifier and
  the chat's side panel.

## 2027-01-01: restructure, phase 5, studio web, asset library

- `packages/studio-web/src/assets/` now holds the library page with its grid, table, filters and
  toolbar, the level, licence and status badges, and the version list, version summary, provenance
  tab and delete confirm of the asset page. Types are in `types/assets.ts`.
- The app passes in the publish button, its ways to bring assets in, and the words that speak of
  the game. How a provider fits the machine (`fit-badge.tsx`) stays in the app.
- The asset page itself stays in the app: its result, 3D viewer, stages and export are about models.
- Two badge hints (`engineVerifiedHint`, `nonCommercialHint`) still speak of a game. Give them
  generic words when a second app is made.
- Left for `studio-web` in the plan (§3.3): agent-drawn pages and conversations (only the asset's
  chat has moved). Plugin slots and replaceable pages are not built: the app passes its parts in
  as props.

## 2027-01-01: restructure, phase 5, studio web, projects, files and history

- `packages/studio-web` now holds the file viewer and version files (`files/`, with `files.css`),
  the files page, the project switcher, the folder and open-project dialogs, the project settings
  (`projects/`) and the history feed (`history/`).
- The app passes in the readable roots of the files page, its words for a project
  (`project-text.ts`), the "New game" form, and what a version is measured by (`version-facts.ts`).
- Next in studio-web: the asset library.

## 2027-01-01: restructure, phase 5, studio web, notes and reviews

- `packages/studio-web` now holds the notes panel (`notes/`, with the asset's agent chat), the
  approval gates and the reviews page (`reviews/`) and their types (`types/reviews.ts`).
- The app passes in what is about one kind of asset: what is shown before a download is accepted
  (`evidence`, Apollo's marketplace listing), the request sent to the asset's agent, and the
  after picture on a note (`renderAfter`, drawn with the 3D viewer).
- Next in studio-web: projects, files and history; then the asset library.

## 2027-01-01: restructure, phase 5, studio web, board and autopilot (branch `feat/studio-board`)

- The task board, task sheet, autopilot switch and the team and criteria editors are in
  `packages/studio-web` (`board/`, `autopilot`, `task-editors`, `types/tasks`).
- Starting a task and reviewing its branch stay in the app, since branches are Apollo's
  (`studio/branches.py`): `app/(app)/board/page.tsx` passes `start` and `reviewHref` to `Board`.
- The dashboard's task card (`overview-cards.tsx`) and `build-button.tsx` stayed, using those parts.
- The package calls chat routes with `@workspace/assistant/api`, not the app's generated types.

## 2027-01-01: restructure, phase 5, studio web, first part (branch `feat/studio-web`)

- `packages/studio-web` holds the studio client (`api`), live refresh (`live`), the page context for
  agents and the shared page parts (`ui`, once `components/studio/common.tsx`).
- The app calls `configureStudio({ storagePrefix: "apollo" })` in `components/shell.tsx`, so the
  browser keeps its project under the same key. `NOTIFY_KEY` stayed in the app.
- Next: the features on top of it, one pull request each: task board and autopilot, notes and
  reviews, projects, files and history, the asset library.

## 2027-01-01: restructure, phase 5, the workflow editor (branch `feat/flow-editor`)

- `packages/flow-editor` holds the editor, the node card and settings, and the graph model
  (`model/{workflow,edit,subgraphs}`, once `lib/studio/`). It is built on the template's `packages/flow`.
- It ships its own strings (`src/locales`, namespace `flowEditor`), merged in by `app-locales/index.ts`
  and checked by `test/locales.test.mjs`, since `check:i18n` does not read them.
- Run results, gates and previews stayed in the app: `components/studio/node-run.tsx`, given to the
  editor as `renderRun`. Wheel families, node icons and uploads are in `editor-host.ts`.
- The template's wheel names its catch-all family "More nodes", like its paging slice. Apollo passes
  its own catch-all ("Other"); fix the default in the template.
- Next in phase 5: `studio-web`.

## 2026-12-31: restructure, phase 4, studio server, second part (branch `feat/studio-library`)

- `muse_studio` now also has the asset library (`assets/`), its routes (assets, checks, details,
  outputs, notes, files), preview, files, phone sharing, library import, agent workflow nodes and
  the page tools. Apollo's host gives the asset categories, export targets and readable folders.
- Stayed in Apollo: the marketplace (`studio/market.py`), publishing and engine exports, builds,
  play, design, overview, and the other assistant tools (`studio/tools`, `studio/game_tools`).
- Server: 299 passed, 1 skipped; ruff clean; `pnpm gen:api` changes nothing. Not checked: browser
  tests, Windows, a real agent or model run.

## 2026-12-31: restructure, phase 4, studio server, first part (branch `feat/studio-server`)

- `packages/studio-server` (`muse_studio`): projects, task board, agent team, autopilot, activity,
  asset conversations, agent-drawn pages and change watching. It never imports Apollo.
- Two protocols in `muse_studio/work.py`: `Work` (where an agent works; Apollo: a Git branch,
  `studio/branches.py`) and `Checks` (how a result is checked; Apollo: recorded test runs). Apollo's
  names, roles and tool groups are in `studio/studio_host.py`.
- Server: 299 passed, 1 skipped; ruff clean; `pnpm gen:api` changes nothing; the server image
  builds and starts. Not checked: browser tests, Windows, a real agent run.
- Left for the second part: asset library, reviews, notes, preview and files.

## 2026-12-31: restructure, phase 4, engine server (branch `feat/engine-server`)

- `packages/engine-server` (`hephaestus_server`): the run store, engine process calls, command forms,
  workflow files, asset runs, and their routes (runs, workflows, providers). It never imports the
  studio; Apollo gives it projects, keys and file names in `prometheus/studio/engine_host.py`.
- Stayed in Apollo: `/connected`, `/blender-helpers`, the list of commands agents may not run
  (`studio/agent_commands.py`).
- Server: 298 passed, 1 skipped; ruff clean; the OpenAPI is identical to `main`. The server image builds and starts (web stage skipped: Docker
  ran out of memory here). Not checked: the full image, Windows, browser tests, a real run.
- Next: `studio-server` with the two protocols (PLAN_RESTRUCTURE §3.3), its own pull request.

## 2026-12-31: restructure, phase 0 (branch `docs/restructure-plan`)

- Plans: `PLAN_RESTRUCTURE.md`, `PLAN_VIDEO_APP.md`; decision: ADR 0013.
- Added `test_project_boundaries.py` (22 upward imports listed) and `test_contracts.py`.
- `apps/server/tests/test_boundaries.py`: the template part does not import the studio. The web code
  has no boundary check yet.
- Repositories `hephaestus`, `muse`, `dionysus` created (empty), cloned next to `apollo`.
- Phase 1 done: no engine module imports a higher project (12 entries into games remain, for phase
  2). Providers register through `PROVIDERS` in their module; `order` keeps the old order. The app
  profile (`core/profile.py`, `core/apollo_profile.py`) gives the name, asset choices and file
  rules. `workflow/records.py` is split, with `versions.py`. The server's knowledge of library files
  is in `hephaestus_server/library_format.py`, checked against the engine by a test.
- Phase 3 done (branch `feat/template-packages`): Apollo is on the template's server packages
  `platform`, `assistant` and `automation` (`apps/server/packages`, template `efbecf4`), taken with
  `update-app` in two steps. The studio's `show_ui` now builds on the template's
  `prometheus.assistant.interface.ui_tools`. Server: 297 passed, 1 skipped; web checks pass; the API
  schema is unchanged. Browser tests, container build and Windows run in CI. The template packages
  are changed in the template, not here.
- Phase 2: the code is in `packages/{hephaestus,muse,apollo}` (import names `hephaestus`, `muse`,
  `apollo_games`); `packages/pipeline` keeps `python -m tools`, old module names (`tools/_alias.py`,
  `_moved.py`), `config/`, `qa/` and the app's tests. What spans packages comes from the app profile
  (`apollo_games/profile.py`). Phase 2 is done: the engine's and `muse`'s tests are in their own
  packages and run without games; each model has its folder in `muse/models/<name>/` (provider,
  install, `component.py` with its Downloads rows); commands and downloads are found by themselves.
  Not moved: the licence opt-in warnings of some models stay in the engine (they gate approval), and
  built-in pipelines are one `muse` registry, so an app cannot add its own yet (phase 5a).
- Known, older than the split: `apollo_games/test/unreal.py` imports `tools.unreal.runner`, which
  does not exist.
- Not verified: the container image build, Windows, Linux, any real model run after the move.
- Plugins are now in the plan (§3.6, phase 5a).
- Fixed on the way: `.usdz` files in a project are now offered for import.
- Moved to phase 2, so files move once: renaming `tools` into packages, and one folder per model
  (components are still listed by hand).
- Tests on macOS: server 294 passed, 1 skipped, ruff clean. Engine 32 and `muse` 273 (1 skipped)
  passed; app 293 run, 2 errors because the system Python has no `numpy`. Windows, Linux and the web
  checks not run.
- Trial: one Wan 2.1 VACE image-to-video clip (576x320, 33 frames, 20 steps) took 29 min and was not
  usable.

## 2026-12-31: Direct3D-V3 as `mesh.refine` (branch `feat/direct3d-v3`)

- See `PIPELINES.md` §2j2. `direct3d_setup.py` pins upstream, weights, encoder, FlashAttention and
  nvdiffrast; `ai_scripts/direct3d/refine.py` uses upstream's Python API.
- **Never run**: no NVIDIA card here. Not tried: the install, the run, the gated download. To check
  on the first real run: that a `mesh.from-image` result lines up with the picture as the coarse
  mesh (the runner assumes Y up, front +Z), the memory it needs, and whether `--no-build-isolation`
  finds every build tool.
- VecShape and Qwen (owner asked, 2026-12-31): `providers/direct3d_inputs.py`, template
  `direct3d-model`. Never run either. Qwen's text encoder alone is 17.5 GB; the GPU memory it needs
  is unknown.
- Not built: ROCm, Windows, a step in `prop-3d`.
- Painting without nvdiffrast would make it usable for a game sold: upstream only uses it to
  rasterize the UV atlas (`direct3d/texture/bake.py`).

## 2026-12-31: lists, comments, Labs and the Blender add-on

- What is pending is in `PLAN_NEXT.md`.

## 2026-12-30: the model-backed nodes

- Engines live in `~/apollo/engines/{speech,vision,kimodo,voice-change}`, each set up by a
  `tools/core/*_setup.py` that pins versions, revisions and checksums. LaMa is in
  `~/apollo/models/layers`; Marigold, LayerD and the camera-angle LoRA are in the Hugging Face cache.
- Vision has two uses: depth and pose, and LaMa inpainting for `image.layers`.
- Kimodo names the thigh `LeftLeg` and the calf `LeftShin`; the provider renames joints to Mixamo's.
- `rig.apply-motion` turns the model's arms and legs to the motion's rest angle first (A-pose
  against T-pose). Hands follow their forearm.
- `audio.repaint` needs ACE-Step's turbo model, VAE and text encoder, not its song planner. Run on a
  20 s track: outside the chosen span it matched the source, and the new span was about twice as
  loud. `audio.music` still asks for the planner to be installed.
- FLUX klein edits ignore "left", "right" and "walking, knee raised": describe the leg shapes.
- A build script (sandboxed on macOS) cannot write into an agent step's output folder; the step
  copies the model with a shell command, which asks first.
- `audio.change-voice` run once, on two preset voices: the words were kept and the pitch moved to
  the target voice's. 10 s for a 4 s clip. Not listened to.
- `mesh.run-script` runs a script nobody read, so it refuses without the macOS sandbox. Run once
  (a monkey head). `mesh.build` still asks first.
- `export.interactive` (`viewer.py`, `viewer.js`): seen in a browser on a static model and on one
  skinned, textured character playing one clip. The camera frames the space the chosen clip uses.
  The pull-apart slider, several clips and unskinned animated nodes were not tried.
- Video: cut, join, frames and from-frames run once on a test clip.
- Wan 2.1 VACE on a 16 GB M1 Pro: `video.between`, 17 frames at 320x320 and 20 steps, took 7 minutes.
  It needs `accelerate` in the AI environment. `video.generate` alone was not run.
- `video.lipsync` and face restoration run once on one generated, front-facing portrait: the mouth
  moved with the speech and the chin's stubble was smoothed. Not tried: a video input, drawn or
  side-on faces, more than one face. MuseTalk's own code is not used: the face box and blend mask
  come from MediaPipe.
- `image.join-ends` run once, on a plain gradient: the columns meet across the edge. Not tried on a
  drawn panorama. It is not part of the "Text to panorama" template, which would then need Vision
  and Layers downloaded.
- `video.remove-background` run on a test pattern with `flat` and `model`: both files carry alpha.
  Not tried on footage of a person.
- `video.track` run once on a clip of one walking character: the mask held. Takes one point, one
  object. `mesh.orbit` run once on a static scene. Surface maps run once on a skinned character
  through `mesh.project-views`: both maps landed on the UVs; how they look lit was not judged.
- Projection occlusion is per vertex (ray cast), so it is coarse on low-poly models. It ran once on
  the camp model; the result was not compared with the old painting.
- New video, list and page nodes each ran once on test files. `video.sprites` with `model` not tried;
  the safety, advert, comic, figure and find templates only compile.
- `mesh.name-parts` run once with typed names; the `guided-named-parts` template's agent step not tried.
- `mesh.split-parts` renders ten views, has SAM 2 mask each, and matches the masks across views.
  Seen on one knight model: eight parts.
- Sound tags in `audio.clone`: `[laugh]` and `[sigh]` made the clip longer in four runs each and
  were not transcribed as words. Not listened to. Other tags not tried.
- Seed-VC is GPL-3.0: only its own script runs, as a separate program. Apollo holds none of it.

## 2026-12-30: the nodes that need no download

- New nodes and templates are listed in `CHANGELOG.md`; what is left, and why, is §5 of
  the node plan.
- Run for real on macOS (16 GB): the art guide template (PDF to picture to check), multi-reference
  `image.edit`, sheet, mask, keep-subject and export nodes, relief, render, watertight with textures,
  bake, attach, audio edit, applying a motion, pose check, EXR, USDZ import, FBX at a set size.
- Weak: widening a picture on a plain background left the new bands nearly blank. Not tried on a
  scene.
- Apply-motion was only tried with a motion taken from the same skeleton, as GLB and as an FBX with
  `mixamorig:` names that we exported. No file from Mixamo tried. An FBX without a mesh holds no
  rest pose and comes out wrong.
- Pixal3D took about 35 minutes for one modular piece; the five-piece template takes hours.
- `image.to-svg`, `rig.sprite-frames` and `mesh.project-views` run for real. Projection was checked
  with channel-swapped renders of one prop (all four sides lined up); **not tried** with pictures a
  model repainted, so the `guided-retexture` template is unproven until it has run.
- Lists as values are not built.
- Every node added before those three was drawn in the web editor, unwired. **Not tried:** installing the PDF reader from
  the Downloads tab (it was shown as installed), running the new nodes from the browser beyond
  the template runs, Windows, Linux.

## 2026-12-30: no lost workflow saves (branch `fix/workflow-save-conflict`)

- `GET` of a workflow gives the `revision` (hash) of its file; a `PUT` over a saved one must send it
  and gets 409 otherwise, for standard and asset workflows. The agent's `save_workflow` takes it
  too. The editor asks: load the saved graph, or replace it.
- A script or MCP client that overwrote without reading now gets 409.
- The check holds within one server process, not against a program writing the file itself.
- Checked on macOS: server tests and ruff, web lint, i18n, typecheck, build, browser tests for the
  workflow and agent-context specs (Chromium). **Not tried:** Windows, Linux, a real agent. New
  strings are not reviewed by speakers.
- First step of `PLAN_FLOW_EDITOR.md` (React Flow's Pro features, own code; nothing else built).

## 2026-12-30: inpaint, LoRA, ControlNet, area, latent and upscale nodes, step 6 (branch `feat/lora-inpaint`)

- `diffusion/runtime/{guidance,mask,upscale}.py`; a conditioning is now a list of parts.
- Run for real on macOS (Metal, 16 GB, SD 1.5): inpaint with all six samplers, area prompts, a
  second pass at 768, Real-ESRGAN 512 to 2048 (4 s), and the two new templates from the command
  line. **Not tried:** the web editor with these nodes beyond drawing the templates, CUDA, CPU.
- Attention is sliced on Metal: without it a 768 step took about 44 s, with it under 4 s.
- Guidance must compare positive and negative over the same area: with a full-frame negative,
  area prompts came out as garbage.
- LoRA (own merge, no `peft`), ControlNet and `lcm`: run with the LCM LoRA and the scribble
  ControlNet, installed by `apollo component install` into `~/apollo/models/`; sketch to picture
  also from the web editor. A text-encoder LoRA was only tried with made-up weights.
- **Not tried:** removing those two from the Downloads tab, the tab itself in a browser, a LoRA or
  ControlNet other than these.
- Not built: a second architecture, ControlNet preprocessors (pose, depth, edges).

## 2026-12-30: shaped answers from the agent step (branch `feat/agent-presets`)

- `answer`, `choices` and `schema` on `agent.run`: see `PIPELINES.md`. Start of phase 4 of
  the node plan.
- Run for real once each on macOS with `omp` and `kilo/openrouter/free`: a choice and a JSON
  object, both accepted on the first reply. **Not run for real:** the second request (tested with a
  stand-in app).
- Not built: reading documents, the style sheet and the check against it.

## 2026-12-30: guided templates and `text.join`

- Rest of phase 3 of the node plan: see `PIPELINES.md`, "Guided templates and joining texts".
- `guided-game-asset` run for real once on macOS (16 GB), from "a mossy stone well" to a package:
  `omp` with `kilo-auto/free`, mflux FLUX.2 Klein, Pixal3D, Godot verified, 19,974 triangles.
  Drawing took 7 min (768x768) and the mesh 38 min; nothing was done to make either faster.
- The other three templates were run once each on the same Mac, checkpoints approved by the agent
  that ran them:
  - `guided-sketch-asset` (a chest): packaged, Godot verified, mesh 22 min. Shape and star kept;
    brass came out as wood; blotchy texture on the side away from the drawing.
  - `guided-art-directions` (a well): ten looks in about 16 min. Several barely differ (flat vector,
    cel and low poly; realistic and paper cut from the original); pixel art is not pixel art.
  - `guided-animated-character` (a blacksmith): rigged, walk and idle work. Claw-like hands,
    smudged face, small in the preview picture; 0.87 m tall, since fixed to 1.8 m (not re-run).
- The agent steps of the sketch and art directions need a model that sees pictures. With
  `kilo-auto/free`, `omp` tried a paid model (402), then waited on a shell approval until the
  30 minute timeout. `kilo/openrouter/free` worked. The step now says it is waiting
  (`agent-<node>.waiting.json` in the run's folder, `waiting` on the version's stage). Seen on the
  editor's node with `omp`; the asset page's stage list was not opened.
- **Not run:** `text.join` with agent-made texts (tested with `text.value`). Windows, Linux: not
  tried.
- Laid out again after `feat/node-properties` made cards taller: card heights are estimates in
  `guided_templates.py`, checked against the editor before any run, not with run pictures on them.
- A template with frames now keeps its own layout when used (`layoutTemplate`); **Arrange** still
  moves the nodes out of their frames.

## 2026-12-30: properties on nodes and a node wheel (branch `feat/node-properties`)

- The node inspector is removed; `components/studio/editor/node-{actions,options,title,wheel}.tsx`
  and `workflow-node.tsx` hold it now. The wheel's families are by a node type's first word.
- The design follows xyflow/strudel-flow. **None of its code is copied**: its LICENSE is AGPL-3.0
  (its `package.json` says MIT), and Apollo is Apache-2.0.
- `@xyflow/react` is 13: no `colorMode`; the canvas inherits the app's `color-scheme`.
- Cards are taller than before, so nodes saved close under one another can overlap until
  **Arrange**. Keep them `w-64`: generated workflows place them 260 apart.
- Checked on macOS in Chromium. **Not tried:** touch, Safari, Firefox, a screen reader. New strings
  are not reviewed by speakers.

## 2026-12-30: Pillow in the server (branch `fix/server-pillow`)

- The server runs the pipeline with its own Python, which had no Pillow; `apps/server` now depends
  on it. Checked on macOS: `canvas-widen` completes on that Python. The pipeline core is still
  stdlib-only: Pillow is imported by the `2d` provider when it runs.
- Run under a Python with Pillow and no NumPy, two pipeline tests (`RealPreviewThumbnailTest`,
  `BirefNetTest`) error instead of skipping. Not fixed.

## 2026-12-30: loading and sampling nodes, step 5 (branch `feat/diffusion-nodes`)

- `tools/core/diffusion/` (checkpoints and licences; `runtime/` is the torch code, imported only by
  the node worker), `workflow/catalog/diffusion/`, `providers/diffusion.py`. `NodeType.worker` marks
  a built-in node that runs in the worker; a group with one in it runs in the AI Python.
- Run for real on macOS (Metal, 16 GB), diffusers 0.44.0, torch 2.15.0, SD 1.5 fp16: text to
  picture from the command line and from the web editor, picture to picture from the command line,
  and every sampler with every scheduler it takes. 512x512, 20 steps: about 37 s with loading,
  6.9 GB peak. **Not tried:** CUDA, CPU, Windows, Linux, SD 2 or XL (refused).
- The checkpoint here is a link, `~/apollo/models/checkpoints`, to the file in `~/ComfyUI`, with a
  `.licence.json` beside it.
- Not built: separate UNet/CLIP/VAE loaders, `KSamplerAdvanced`, `ConditioningCombine`, batches, a
  model kept loaded between runs, a wired text file as a prompt (value nodes work).

## 2026-12-30: mesh nodes (branch `feat/mesh-nodes`, on `feat/picture-nodes`)

- Phase 2 of the node plan: see `PIPELINES.md`, "Workflows". Tested on macOS with Blender 5.3
  and procedural props. **Not tried:** a rigged model, an image-to-3D model, Blender 4.2, Windows,
  Linux, the files opened in Unity or Unreal.
- `mesh.watertight` and `mesh.unwrap` drop textures; neither bakes them again.

## 2026-12-30: picture nodes (branch `feat/picture-nodes`)

- Phase 1 of the node plan: see `PIPELINES.md`, "Workflows".
- Run for real once on macOS: `image.upscale`, and `image.edit` with mflux FLUX.2 Klein. **Not
  tried:** `image.edit` with stable-diffusion.cpp, either on Windows or Linux, the new nodes in the
  web editor.
- Known gaps: fewer filters (no weather, distortion, blend modes or colour matching), one
  font, GIFs from numbered frames only.
- `image.crop` and `image.paste` overlap `ImageCrop` and `ImageCompositeMasked` from the basic nodes;
  they add the region `mask.stitch` reads, feathering and negative positions. Merge or keep: open.

## 2026-12-30: basic and value nodes, step 4 (branch `feat/utility-nodes`)

- `workflow/catalog/basic/` (21 nodes), `imageops/basic.py`, `values.py` (safe arithmetic),
  `workflow/valued.py`. A setting is a connection port (`NodeType.takes`); value nodes are folded
  into settings at build time, so the engine is unchanged. The editor shows setting ports once the
  graph has a value node.
- Compared pixel by pixel with ComfyUI 0.50.0 as a black box; none of its code was read.
- Not built: `ImageBatch` (a port is one file), switch for pictures, loops, and value outputs that
  depend on a file (such as a picture's size). The loaders name their setting `path`, not `image`.

## 2026-12-30: the agent node (branch `feat/agent-node`)

- `agent.run` and `text.value`: `PIPELINES.md`, "The agent node".
- Run for real once on macOS: `omp` with `kilo-auto/free`, a wired prompt, one approved write, a
  JSON file and a reply. A plain model was only faked. **Not tried:** Windows, Linux, pictures as
  context with a real model, another agent.
- Gaps: no approve-everything setting, so an unattended step waits for its permission cards; `role`
  is typed, not picked; a chat started after a server restart goes to the first admin.

## 2026-12-30: the agent knows what is on screen (branch `feat/agent-context`)

- Page and `@` context are text attachments named `@…` (`lib/studio/page-context.ts`,
  `assistant-extension.tsx`): the chat shows them, and retry resends them. A name can't hold `:`.
- A page says more than its address with `usePageContext`; only the workflow editor does yet, and it
  doesn't say which node is selected.
- `studio/tools/workflows.py`: the agent's workflow tools. Not tried: a real model or agent, or a
  workflow with large build scripts (read gives the whole graph).
- Checked on macOS: server tests and ruff, web lint, i18n, typecheck, build, browser tests with the
  scripted model. `assets.spec.ts:186` failed once on a menu re-rendering, then passed. Translations
  not reviewed.
- `components/studio/editor` has no conflict view: an outside save while there are unsaved edits
  still only says so, and Save writes over it.

## 2026-12-30: drawings from SVG (branch `feat/svg-drawing`)

- `image.from-svg` → `check.drawing` → `export.drawing`, template `sprite-svg`
  (`tools/core/drawing.py`): a hand- or agent-written SVG is a version's source.
- Checked on macOS with Godot 4.7.2: the 23 SVGs of Dungeon Heart's `art/vector` all complete with a
  64x64 frame. Only `watch`'s picture was looked at; none was compared pixel by pixel with the game's.
- **Not tried:** Windows, Linux, the web app, an agent running the template.
- Gaps: nothing copies the package into the game project; one drawing per version, so a sprite in
  layers (spikes base and blades) is one asset each; an agent-written SVG is not counted as
  generative AI in the disclosure report.

## 2026-12-30: ComfyUI node, step 3 (branch `feat/comfy-run`)

- `tools/core/comfy/` (workflows and approval, input mapping, HTTP client), the rewritten `comfyui`
  provider, `comfy.run`, `apollo comfy`, `/api/studio/comfy-workflows` and a card on the Workflows
  page (`components/studio/approvals.tsx` is shared with node packs). `tools/core/trust.py` holds
  what a person approved, for packs and ComfyUI workflows.
- Proven on macOS with ComfyUI 0.50.0 (`~/ComfyUI`, its own `.venv`, SD 1.5 fp16 checkpoint; start
  it with `.venv/bin/python main.py --listen 127.0.0.1 --offline`): text to picture, then picture to
  picture with the upload, made one version; paid, missing, rejected, failing and cancelled runs
  answered as meant. Run from the command line; the Workflows page card was not tried against it.
- `--offline` leaves paid API nodes out of ComfyUI altogether.
- Pictures only: no audio, video or mesh out. API exports only, not the editor's format.

## 2026-12-30: the six new engines run (branch `fix/engine-runs`)

- A small project for each, run through `play.session` on macOS: Bevy 0.20.1, Ebitengine, pygame-ce
  2.5.9, LÖVE 11.5, Defold 1.14.2 (bob), Rojo 7.8.1. Tests, simulate and export worked where the
  engine has them; a failing test failed the run for Bevy, Ebitengine, pygame and LÖVE.
- Fixed: the pygame and Bevy bugs in `CHANGELOG.md`.
- **Not tried:** Windows, Linux, a `.rbxl` in Roblox Studio, a Defold or Ebitengine build launched,
  an agent doing any of it. Bevy was built without its default features (no rendering).

## 2026-12-29: game picture nodes, step 2b (branch `feat/game-nodes`)

- `tools/core/imageops/`: one module per concern, each listing its `Operation`s; the `2d` provider
  runs them, and each has one node in `workflow/catalog/{image,sprite,tile,mask}/`. Own code, Pillow
  only: nothing ported, nothing downloaded.
- `tools/core/game_templates.py`: template workflows written as graphs, listed by
  `workflow_library`.
- Math, switch, list and loop are not here: they need value ports in the engine
  (`PLAN_COMFYUI.md` §7 step 4).
- Not done of §9 items 3 and 4: grid detection finds only an even grid from the corner;
  `tile.edges` does no corners and writes no Godot TileSet; no autotile blob set, no rig parts.
- Tests with Pillow: run the suite with a Python that has it (the AI environment's). Checked on
  macOS; the pictures were small ones made by the tests, not real game art.

## 2026-12-29: skills and tools on demand (branch `feat/engine-skills`)

- 80 of the 82 skills of gamedev-skills/awesome-gamedev-agent-skills @ 07bce98 in
  `packages/pipeline/skills/`; its NOTICE says which were left out and why. Not its site, evals or
  tests. `list_skills` (`studio/tools/skills.py`) filters by engine, lists the library by name and
  searches with `about`.
- In the app, tools outside `ALWAYS_LOADED` (`studio/tools/__init__.py`) and integrations' tools are
  `defer_loading`; `assistant/chat.py` loads a helper's at once. `mcp_server.py` has the opt-in
  `?load=on_demand`. A chat's own agents (Claude Code, omp, OpenCode) are given tools as before:
  approvals and `show_ui` need each call's name. These touch template files, to port back.
- Six more engines (`play/engines/`, `command_line.py` their base; detection in the pipeline's
  `engines.py`): tests, simulate and export by command line, no live play, no sandbox, no new-game
  template, assets package as before. **Tried with no real engine or game**: the tests check
  detection and that each makes commands. The commands themselves are unverified.
- Studio tools were not merged: the similar ones differ in what needs approval.
- Not tried: a real model, real agent or real MCP client with any of this. A small local model may
  search badly. Some skills name scripts or skills Apollo's agent can't run or doesn't have, and
  `steam-publish`, `itch-publish` and `game-jam` describe uploading builds.

## 2026-12-29: workflow editor, step 2 (branch `feat/node-step-2`)

- `tools/core/workflow/modes.py`: muted and bypassed nodes, reroutes and notes are taken out of the
  graph before it compiles. `mode` and `groups` are new in `apollo.workflow/1`.
- New nodes: `image.pagan`, `audio.segan`, `image.pad-atlas`, `image.report`, `utility.reroute`,
  `utility.note`. None has been run with its real tool: they compile to the right provider.
- Web: `lib/studio/workflow-edit.ts` and `components/studio/editor/`. ComfyUI's primitive node is
  answered by sharing one workflow input between settings.
- Subgraphs: `tools/core/workflow/subgraphs.py` flattens them before anything else sees the graph.
  `lib/studio/subgraphs.ts` mirrors its naming (`flatNodes`) to show a run on a subgraph's node:
  change both together.
- Subgraph gaps: they live in one workflow file, with no library of them; no run results inside an
  opened subgraph; `editable` does not repoint the file of a subgraph used twice.
- Known gaps: **Arrange** moves nodes out of groups; a run still asks for an input only muted nodes
  take; dropping a picture does not read a workflow from it.
- Checked on macOS: pipeline tests, server tests and ruff, web lint, i18n, typecheck and build, all
  browser tests. **Not tried:** Windows, Linux, a real run with a muted or bypassed node from the web.
  Translations not reviewed.
- Next: `PLAN_COMFYUI.md` §7 step 2b.

## 2026-12-29: large modules as packages (branches `refactor/workflow-package`, `refactor/studio-server`, `refactor/studio-web`)

- `tools/core/workflow.py` → `workflow/`: a module per node type in `catalog/`; node special cases are
  `NodeType` flags and hooks.
- `tools/core/pipelines.py` → `pipelines/`: `params`, `steps/`, `builtin/`, `registry`.
- `tools/core/cli.py` → `cli/`: a module per command, `asset/` for the library's.
- Also `components/` (a module per family; `Recipe` replaces the per-id `if` chains), `pipeline/`
  (`model`, `planning`, `engine`, `records`), `glb/`, `outputs/` (a function per check and per format),
  `providers/` (`contract`, `assessment`, `registry`) and `tools/test/`. The two mesh validation
  profiles share one function, and no production module imports another's `_private` name (scripts run
  by path aside).
- Server: `studio/api.py` → `studio/api/` (a module and router per area), `play/` (a class per engine
  in `engines/`), `tools/`, `assets/`, `game_tools/`, and `task_list.py` out of `overview.py`.
- Web: the large Apollo pages and panels are split into folders under `components/studio/`, types
  into `lib/studio/types/`. Template files are untouched.
- Not split: the scripts Blender runs (`kiln/`, `blender_helpers/`, `ai_scripts/`), with nothing to
  compare them against, and `lib/addon_manifest.py` (vendored).
- Compared before and after, identical: node types and template stages, the built-in pipelines' stages
  for 492 parameter sets (function module paths aside), and every `--help` text and 70 commands' output,
  and the OpenAPI document. Everything external was faked: no real model, engine or download ran. The stage
  cache empties once, as for any change under `tools/core`.
- Fixed on the way: `asset inspect` crashed (`UnboundLocalError`); `qa run` exited 0 without doing
  anything because `lib/cli.py` did not route it (not tried against a page); `test
  unit|integration|gameplay` raised `NameError` (`REPO_ROOT`); Unreal gameplay tests ran twice.
- **Found, not fixed:** `tools.unreal.runner`, which the Unreal tests import, does not exist in this
  repository.
- Checked on macOS only; CI covers the rest.

## 2026-12-29: custom nodes, step 1 (branch `feat/node-engine`)

- `tools/core/nodes/` (packs, grouping, worker), provider `node-worker`, `nodes` command,
  `/api/studio/node-packs`, **Node packs** on the Workflows page. `PIPELINES.md` §2r.
- The package imports nothing of the game studio, for a later video app (test `EngineStaysApartTest`).
- Checked on macOS: pipeline tests, server tests and ruff, web lint, i18n, typecheck and build, the
  `node-packs`, `workflows` and `shell` browser tests. **Not tried:** Windows, Linux, a pack that
  needs packages. Translations not reviewed.
- Known gaps: Steam disclosure does not count a custom node as generative AI, even if it is one; no
  packages or environment per pack (the worker uses the pipeline's Python).
- Found, not fixed: `test_a_projects_workflows_are_kept_checked_and_run` saves to the person's real
  `~/apollo/source-assets/workflows/`; if it fails midway the file stays and fails the next run.
- Next: `PLAN_COMFYUI.md` §7 step 2.

## 2026-12-29: ComfyUI-style engine, the plan (branch `feat/node-engine`)

- `PLAN_COMFYUI.md`. A proposal: nothing built, ComfyUI not run.
- Owner chose Apollo's own engine and nodes, working like ComfyUI, plus one node that runs
  ComfyUI workflows.
- Found by reading: the `comfyui` provider likely cannot work (§5).

## 2026-12-29: new assets from workflows (branch `feat/new-asset-workflow`)

- Owner: standard workflows are what a new asset starts from; an asset's own is saved with the asset
  (`<asset>/workflow.json`) and becomes standard only when saved as one.
- `workflows.of_asset` gives the saved file, or the latest version's graph when that is newer and was
  made another way. The editor is `/workflows/edit/?asset=<id>[&from=<version>]`.
- The assistant's button is hidden on an asset's workflow: its tools save standard ones only.
- Workflows that **Edit workflow** saved before (`<asset>-<version>`) stay listed.
- Not tried: a real model or a remote provider from this page.

## 2026-12-29: results on workflow nodes (branch `fix/preview-thumbnail`)

- A workflow opened from a version (`<asset>-<version>`) shows that version until it has its own run.
- Editor cards list everything a node made; check reports show their error and warning counts. The
  asset page's canvas shows a finished stage's pictures and sounds.
- Checked: web lint, i18n, typecheck and build; both canvases in a browser on a copy of one crate.
  Not seen: audio, sprite, material or script outputs.
- Layout rows are 280px. Workflows already saved keep their positions until tidied; a card with a
  long file list or two rows of pictures can still overlap the one under it.

## 2026-12-29: batch runs and live nodes (branch `feat/workflow-batch`)

- `CanvasContext` in `workflow-node.tsx` gives nodes "run up to here" and the live run, so the
  editor component is not touched.
- Batch rows are client-side: they are gone on reload, the runs stay in the queue.
- "Ask Apollo" only opens the panel. Not tried: a real agent reading or saving a workflow.
- Not built: picking one of several variants on a wire, comment pins on the canvas,
  pausing a run, sharing or calling a workflow as an API, Unity and Unreal export nodes.

## 2026-12-29: build scripts as nodes (branch `feat/build-script-nodes`)

- `mesh.build` (provider `blender-build`), `workflow.scripted`, `build_scripts.history`.
- Run for real with three small scripts, sandboxed, then with one edited. Not run: a rigged or
  animated model, a chain that starts from a version, a script that writes files beside itself.
- Every changed step, and each one after it, asks a person. The owner may want one approval for a
  chain, or none for text identical to a script that already ran: ask before changing it.

## 2026-12-29: node search, providers, inputs (branch `feat/node-editor`)

- `components/studio/node-picker.tsx`; `ask`, `keep`, `setDefault` in `lib/studio/workflow.ts`;
  `providers` in `workflow types`.
- A `list` setting cannot be made an input. Inputs keep the setting's name as title.
- Still not built: the wire picker, subgraphs, a ⌘K shortcut for the picker.

## 2026-12-29: runs on the workflow canvas (branch `feat/workflow-canvas`)

- The editor reads the latest `workflow-<id>` version of the chosen asset (`workflow-run.ts`). No
  server change.
- `change` and `request` gates are read on the asset page first; the others are decided on the node.
- Checked: web lint, i18n, typecheck, build and the `workflows` spec; a procedural run looked at in
  headless Chromium. Not tried: a run with sounds, or one long enough to watch a node running.
- Still missing: batch runs, the assistant panel beside the canvas, node
  progress and log inside the card, run or forget one node from the editor.

## 2026-12-29: every version keeps its workflow (branch `feat/version-workflow`)

- `workflow.editable` is what the editor opens from a version. `record["workflow"]` still means "ran
  from a workflow"; built-ins keep `graph`, so resume and runs from a stage are unchanged.
- Run for real: a procedural prop and an imported GLB. Not run: versions made from pictures.
- An agent's `run_build_script` steps are not nodes: the graph of its model starts at the import.
  Ask the owner whether the scripts should become nodes.

## 2026-12-29: template library (branch `feat/workflow-library`)

- Templates are in `tools/core/workflow_library.py`, generated from the built-ins at each request.
  The Workflows page shows them as cards and can duplicate a saved workflow.
- Titles and descriptions are English, like pipeline titles.
- Next (owner, same day): every version keeps its workflow, agent-made ones too, and the asset opens
  it in the editor. Then the editor: node search, a node's provider, making inputs.

## 2026-12-29: recursive asset import (branch `feat/recursive-import`)

- `projects.import_assets` searches subfolders for `asset.json` with an `apollo.asset/` schema.

## 2026-12-29: board priority and dependencies (branch `feat/board-priority-deps`)

- Columns sort by priority, as the autopilot takes tasks. The new-task dialog sets `depends_on`.
- `plan_task` requires `priority` and `depends_on`, so agents can't leave them out.
- Checked: server and pipeline tests, web checks and build, the `game`, `mcp` and `external-agent`
  specs, and the new-task dialog and column order in headless Chromium.
- Not tried: a real model planning.

## 2026-12-29: marketplace GLB files (branch `fix/market-glb-uris`)

- `market._check_model` covers every downloaded `.gltf` and `.glb`. A new source that writes a model
  file itself must call it.
- Not looked at: models returned by remote generation providers, which also go to Blender.

## 2026-12-29: every built-in as a starting point (branch `feat/workflow-starting-points`)

- A version is typed as text in the run dialog (`v0001`); there is no picker yet.
- Not in the app yet: duplicating a saved workflow, making inputs in the editor, choosing a node's
  provider there.

## 2026-12-29: marketplace nodes (branch `feat/workflow-market`)

- Every built-in exports as a workflow.
- Marketplace nodes are named `listing` and `download`: the server's person-only gate and both
  approval screens look for those names.
- Not run for real: a listing or a download (they go to the marketplace).
- Not in the app yet: duplicating a saved workflow (a new one can start from a built-in), making
  inputs in the editor, choosing a node's provider there.

## 2026-12-29: change nodes (branch `feat/workflow-changes`)

- Built-ins that export: all but `market-3d`.
- Run for real with renamed nodes, on a procedural crate: a change script (approved), finishes, a
  spot fix, a copy. Not run: skins (they need a picture and Pixal3D), create-3d, a copy from another
  asset.
- Gates are told apart by stage name (`assets.PERSON_STAGES`, `commands.py`, the asset page), so
  `text.script` and `mesh.change` nodes must be named `script` and `change`. A marketplace download
  node must be named `download` for the same reason.
- Fixed here: a character skin with a web copy could not package (since #116).
- Next: marketplace.

## 2026-12-29: editor line breaks, four legs (branch `fix/workflow-editor-lines`)

- A text setting that may run to several lines goes in `workflow._LINES`.
- `pipelines.steps.rigged_version._four_legged` reads what a version was; use it, not `params["body"]`.

## 2026-12-29: character nodes (branch `feat/workflow-characters`)

- Built-ins that export: the eight before, `character-3d` and `animate-3d`.
- Run for real with renamed nodes on a small generated humanoid: a Rigify character and a preset
  motion, both packaged with the web copy. Not run: a picture, hero face, SkinTokens (it cannot find
  that figure's lower legs), a quadruped, text motions, joint moves, grafting again.
- `version.*` nodes find artifacts by step name, as the built-ins do: a workflow that renames `rig`
  or `body-process` makes versions those nodes cannot take from.
- `animate-3d` is not a starting point in the editor: its version is a setting, not a run input.
- Next: changes (spot fix, skin, change, copy, finishes), then marketplace.

## 2026-12-29: props nodes (branch `feat/workflow-props`)

- Built-ins that export: the six before, `prop-3d-from-brief` and `prop-sheet-3d`.
- Run for real with renamed nodes: a procedural prop with LODs and web copies, a sheet from a model.
  Not run: anything made from a picture or a brief, Kiln, add-ons.
- `prop-3d-from-brief` never gives the mesh step the run's seed (Pixal3D then uses 42). Kept as it
  is; ask the owner before changing it.
- A new node type that reads files goes in `refuse_files`.
- Next: characters; then changes (spot fix, skin, change, copy, finishes) and marketplace.

## 2026-12-29: workflow editor (branch `feat/workflow-editor`)

- Graph editing with undo and redo, asked for by the owner ahead of the order in the next entries but
  one. `components/studio/workflow-editor.tsx`, `lib/studio/workflow.ts`, server `studio/workflows.py`.
- Not built: making inputs, choosing a provider, the ⌘K node picker, the wire picker, opening a
  version's workflow in the editor. `parts` is edited as JSON.
- On `main` too: the e2e phone test fails when run by itself (`playwright test shell -g phone`).
  With no game open the header says "Shared library" and its buttons are 4 px too wide at 390 px.

## 2026-12-29: 2D and audio nodes (branch `feat/workflow-2d-audio`)

- Built-ins that export: `prop-3d`, `sprite-2d`, `tileset-2d`, `texture-pbr`, `music`, `sfx`.
- Check and export steps find their files through their inputs, never by stage id. Keep it so.
- Run for real with renamed nodes: sfx, tileset, material, sprites (imported picture). Not run:
  music, drawing, background removal, pixel redraw, animation parts.
- Next: nodes for `prop-3d`'s other sources and `prop-3d-from-brief`, `prop-sheet-3d`; then
  characters; then changes and marketplace.

## 2026-12-29: node run actions (branch `feat/node-run`)

- The server passes `--files-under` for every workflow run and every resume; `workflow.refuse_files`
  checks it. Any new node type that reads a file must be covered there.
- Agents still cannot run a workflow: `ask_run` knows only the built-in pipelines.
- Next in Phase 2: editing the graph, with undo and redo. Writing a graph from the web makes
  `refuse_files` the guard that matters.

## 2026-12-29: workflow inputs (branch `feat/workflow-inputs`)

- Owner's goal: a node for every step, the built-in pipelines usable as workflows, and their own
  to create and edit. Owner chose to **generate** built-ins from Python, not convert them to JSON.
- Order: run-time inputs (this), node types family by family (2D and audio, props, characters,
  changes and marketplace), a workflow list in the app with Duplicate, then path guards and editing.
- About 50 steps have no node type (rough count). Workflow files are still command line only.

## 2026-12-29: workflow export crash (branch `fix/workflow-export-package`)

- `export` treats `package` as `engine.export` only when it is the engine tail's.
- Of the built-ins only `prop-3d` exports; the others are refused for stages with no node type.

## 2026-12-29: gates on the workflow nodes (branch `feat/node-gates`)

- `pipeline-canvas.tsx` takes `gates`; `READ_FIRST` lists stages decided only in Stages. A new gate
  with its own review material belongs in that list.
- Next in Phase 2: run actions on nodes, then editing with undo and redo.

## 2026-12-29: typed connections (branch `feat/typed-wires`)

- `pipeline-canvas.tsx` only. A made artifact's `kind` says what a connection carries; for a stage
  that has not run, `NAMED` goes by the port or artifact name (grey if unknown).
- Next in Phase 2: run actions and inline Approve/Reject on nodes, then editing.

## 2026-12-29: Stages and Workflow tabs (branch `feat/workflow-tabs`)

- First part of Workflow Studio Phase 2. The canvas is still read only; gates are decided in Stages.
- Next in Phase 2: typed wires and ports, then run actions and inline Approve/Reject on nodes,
  then editing and the node picker. Editing needs file paths guarded before the web can run a graph.

## 2026-12-29: workflow caching (branch `feat/workflow-cache`)

- `tools/core/stage_cache.py`; only pipelines with `cached=True` (workflows) use it.
- The key hashes all of `tools/core/**/*.py`, so any change there empties the cache. Deliberate.
- Workflow Studio Phase 1 is done, except that built-ins stay in Python. Next: Phase 2 (canvas).

## 2026-12-28: workflow files (branch `feat/workflow-format`)

- `tools/core/workflow.py`, `PIPELINES.md` §2r. Phase 1, first part.
- The user agreed: built-in pipelines stay in Python and export their
  graph; they are not moved to JSON files.
- Still open in Phase 1: content-hash cache per node, `--node`, `--until`, `--no-cache`.
- Command line only: node file paths are not guarded for the web app or the assistant.

## 2026-12-28: mobile target (branch `feat/mobile-target`)

- Limits (owner) in `quality.py`; `advise_target` runs for props and characters. Advice only.
- The target does not change the triangle budget or texture size of a run.
- That list is done. Next: Workflow Studio Phase 1.

## 2026-12-28: run again from a stage (branch `feat/run-from-stage`)

- `tools/core/rerun.py`. Approvals of kept stages carry over; the rest ask again (proposed to the
  owner, who answered "next"). Copied stages hold `from` and no `seconds`.
- Not offered to the assistant or agents. Remote stages still need their own opt-in, which the
  button does not give.
- Next in order: the mobile target and verdict, after the owner picks the limits.

## 2026-12-28: check the cut-out first (branch `feat/approve-cutout`)

- Parameter `approve_cutout`, a gate on the `cutout` stage in `_prop3d_stages`.
- Next in order: run again from a chosen stage.

## 2026-12-28: stage times in the plan (branch `feat/stage-times`)

- `progress.add_usual` puts `usual_s` on `pipeline plan` rows; `StageTimeline` shows it.
- Next in order: approve the cut-out before the mesh is made.

## 2026-12-28: read-only pipeline canvas (branch `feat/readonly-canvas`)

- `components/studio/pipeline-canvas.tsx`, `@xyflow/react` 13. Edges are each stage's recorded
  inputs; a stage with none gets a dashed edge from the one before it.
- Asked for by the owner ahead of Workflow Studio Phase 1; that canvas will read
  `apollo.workflow/1` instead of the plan, and add editing and typed wires.
- Checked: web lint, i18n, typecheck and build; `assets.spec.ts` with real Blender; a screenshot at
  1440px. **Not tried:** a phone-width screen, a character or branching pipeline, a run while the
  canvas is open, keyboard use. Translations not reviewed.

## 2026-12-28: the budget follows the detail tier (branch `feat/tier-budget`)

- `pipelines.run_params`; a version records `budget_from_tier` so a new version asks the tier again.
  Versions made before keep their 20,000 when revised from the web form.
- Next in order: usual time per stage in the plan.
- Owner: a read-only canvas of a pipeline's stages comes next, ahead of the rest of that list, with
  React Flow (`@xyflow/react`), which is also the canvas of the Workflow Studio plan.

## 2026-12-28: the pipeline time figure (branch `fix/time-estimate`)

- Step 1 of the ideas plan: `past_minutes` sums the stage seconds in `version.json`, per
  project library. Next in that order: the triangle budget follows the detail tier.
- Owner: the ideas first, then Workflow Studio, one pull request at a time.
- Checked: server ruff and tests; a gated pipeline of built-in stages run, approved and resumed
  with the real engine. **Not tried:** a real asset pipeline, the new-asset page in a browser.

## 2026-12-28: folder dialog race (branch `fix/folder-dialog-race`)

- The flaky "Create here" step of `game.spec.ts`: the first `/folders` listing arrived during
  `fill`, so the path was appended to the home folder. The box is read-only until it arrives.
- A second flake in the same spec: toasts have the `dialog` role, so the gate approval now waits
  for the confirmation dialog only.

## 2026-12-28: tasks start themselves and are reviewed (branch `feat/self-starting-tasks`)

- `studio/autopilot.py`, the Reviewer role, `api/chat.start_reply`; see `GAME_STUDIO.md`, "Tasks
  that start themselves". Switch on the overview's task list and the board.
- Real run on a toy Godot game (omp 19.8.15, `kilo/kilo-auto/free`): built, sent back twice,
  approved on the third review in about 13 minutes, its criterion passing. The first refusal was
  a real bug in the test (`quit(1)` does not stop a script); the second was pedantic. A script
  stood in for the person and approved file edits and Apollo's tools, not commands.
- The first task of that run stalled: the test it wrote never quit, the agent's tool call timed
  out after 10 minutes, and its next write waited for an approval nobody gave.
- The server restart marked the unfinished task "cut off", as meant.
- **Not tried:** a model that isn't an external agent with real weights, a three.js, Unity or
  Unreal game, clicking the switch in a browser, two people.
- Known limit: an agent that asks before every write needs the person there. Template file
  `api/chat.py` changed; not ported to `prometheus-shadcn`.

## 2026-12-28: user guide (branch `docs/user-guide`)

- `docs/USER_GUIDE.md` with pictures in `docs/images/guide/`, taken from a throwaway server with a
  demo game, real Godot and Blender and a scripted model. The capture script was not kept, so a
  changed screen needs its picture retaken by hand.
- Seen while capturing on macOS, not fixed: with the run sandboxed, the Play screenshot of a tiny
  2D Godot game was black (two tries); with `APOLLO_SANDBOX=0` it was right (cause not looked
  into). On Runs, the Status badge is overlapped by the Time column. The Build page's header says
  "Apollo" instead of "Build". The Play picture in the guide was taken unsandboxed.

## 2026-12-28: task board (branch `feat/kanban-board`)

- `/board/` over `apollo/tasks.json` (`GAME_STUDIO.md`, "The board"). Agent running and Review are
  not stored: `studio/activity.py` derives them from the task's chat. `GET /api/studio/board` is
  polled every 3 s; `/overview` is not, as it starts a process to detect the engine.
- Checked on macOS: server tests and ruff; web lint, i18n, typecheck and build; headless Chromium
  on a throwaway server and game with a slow fake model: drag, refused dependency, start an agent,
  running to review, subtask, priority, person, new task, search, 390px width.
- **Not tried:** a real agent, plan steps or tool calls on screen, Stop, the second message,
  linking an asset, keyboard dragging, dark mode, Windows, Linux.
- Not built: avatars, comments, tags, scenes, ordering within a column, a command
  palette (⌘K goes to the search box), a one-click approve (merging stays on the Build page).

## 2026-12-28: browser tests (branch `test/e2e-playwright`)

- `apps/web/e2e/`, run with `pnpm test:e2e`; how, and what is stood in for: `TESTING.md` §2a.
  `specs/game.spec.ts` is the whole journey.
- Checked on macOS arm64: the suite three times in a row, 72 passed, 1 skipped (`real-agent`,
  opt-in); `real-agent` separately with `omp` and `kilo/kilo-auto/free`, passed; web typecheck
  and lint. After the fix below, 72 passed again.
- Linux (arm64 container with 2 GB, one worker): 66 passed, 5 skipped, 2 sound specs refused by
  the memory check (2 GB needed). Windows not tried.
- PR #88: the CI job (`e2e` in `ci.yml`, Linux x86) passed on its first run, 68 passed, 5 skipped.
- Fixed: after a client-side link with `?ask=` (new asset, batch, asset notes) the message box
  stayed empty until a reload; `assistant.tsx` now reads the address in an effect.
- Seen once under load: a message sent right after opening `/assistant/?chat=` went to the
  default model, not the chat's agent. Not reproduced on purpose.

## 2026-12-28: the team is on by default (branch `feat/team-default`)

- `delegation_enabled` now defaults to true; the setting is labelled Team in all locales. Saved AI
  settings keep their value. The chat card still says "Helper: name".
- **Not tried:** the Settings page in a browser, a real model with the team on by default (more
  prompt and tool text: see the small-window note on qwen3:8b below). Translations not reviewed.
  Changes template files; not ported to `prometheus-shadcn`.
- Wanted next (owner): the agents work like a company.

## 2026-12-28: one scroll in the chat (branch `fix/chat-inner-scroll`)

- No height caps or sideways scrolling left in the reply's blocks; wider chat and side panel.
  The queued messages, chat list, canvas and Markdown tables can still scroll.
- Checked: web lint, i18n, typecheck and build; headless Chromium at 1200px with a fake model
  (thought, failed tool call, long code): only the thread scrolls; side panel 384px, no overflow.
- **Not tried:** wider windows, terminal, test result, plan and traceback blocks, a real agent.
  Changes template packages; not ported to `prometheus-shadcn`.

## 2026-12-28: replies in the background (branch `feat/chat-background`)

- `assistant/turns.py` keeps a reply's events; `GET .../events` replays and follows them. The page
  stream sends `reply` when one ends or waits for the person (`header.tsx`, `Notifier`).
- Checked on macOS: server tests and ruff; web lint, i18n, typecheck and build; headless Chromium
  with a slow fake model: leave and return, full reload, queued message, notification toast, no
  toast while the chat is shown, message on disk mid-reply.
- **Not tried:** desktop notification, the side panel, two tabs, a dropped connection in the
  browser (covered by `test_turns.py`), a server restart mid-reply, a real model or agent.
- Queued messages are sent only while a chat is on screen. A reply that needs the person
  notifies too (unit-tested only, not seen in a browser). Changes template files; not ported to `prometheus-shadcn`.

## 2026-12-28: messages refused mid-reply (branch `fix/chat-reply-running`)

- The assistant queues while the open chat is loading, and on a 409 for a new message.
- Checked: web lint, i18n, typecheck and build (the first build failed, an identical rerun
  passed); headless Chromium on a throwaway server with a slow fake model: both cases queued and
  then sent. **Not tried:** a send that fails for another reason, the side panel, a real agent.

## 2026-12-28: playing the exported build (branch `feat/play-exported-build`)

- Run kind `build` (`play.py`); `GAME_STUDIO.md`, "Playing the build". The capture script's work
  moved to `godot_capture_node.gd`, which both ways of running load.
- Checked on macOS arm64, sandboxed, through the API: real Godot 4.7.2 release exports (`.app` and
  `.zip`) of a tiny game, with picture, input and verdict; a broken one failed; the project run
  still pictured and took input. A tiny Vite game, export to verdict, headless, unsandboxed like
  the web game run.
- Seen: a sandboxed release app prints hundreds of macOS "Connection invalid" lines (filtered from
  the shown log) and took 5 to 14 s to its first picture.
- Not verified: the Play page in a browser, a real game (Dungeon Heart), a real agent, Windows,
  Linux.

## 2026-12-28: a printed fail fails the run (branch `fix/printed-check-fail`)

- Third omp run (`kilo/kilo-auto/free`, same game, bug and criteria, inside the sandbox of #78):
  omp fixed it, ran the tests twice with `start_game`, and all three keys counted. With the bug
  put back the refund check failed. No rejected edits in 14 tool calls. Real save unchanged.
- That run showed a printed `fail` with exit code 0 and "0 failure(s)", so the run counted as
  good. Fixed in `play._drive`.
- Checked: server tests and ruff. No model was run after the change.

## 2026-12-28: more of the sandbox (branch `feat/sandbox-gaps`)

- `play.SANDBOXED`: Godot window and export, main folder runs, web tests, simulation and build.
  `sandbox.py --window` allows the services a window needs. Requests to the game moved to
  `studio/play/io/`, so a sandboxed game can't write `results.json`.
- Checked on macOS with real Godot 4.7.2 on a scratch clone of Dungeon Heart, through
  `play.start`: tests, Web and macOS export, window, screenshot, input. A web game with plain
  `node` scripts (nvm) ran tests and build.
- **Not tried:** sound heard by Apollo (the screen used is silent), a real vite or vitest game,
  Linux and Windows export presets through Apollo, a Godot editor script, a controller, the pages.
- Open: `SECURITY.md`, "Still open".

## 2026-12-28: Poly Haven downloads ask first (branch `feat/polyhaven-approval`)

- `get_polyhaven` is gated like `run_pipeline`: an Approve card in the chat, not offered to MCP
  tokens. `proposes` would have let external agents run it with no card.
- Checked: server tests and ruff. **Not tried** in the chat page or with a real agent.

## 2026-12-28: pictures on asset cards (branch `fix/asset-thumbnails`)

- Cards showed only the `preview:png` render. Without one they now draw the main artifact in the
  browser (a model), or show it (an image).
- Checked on macOS: web lint, i18n, typecheck and build; the Assets page in headless Chromium on a
  copy of the library.
- Not verified: `next dev`, an asset whose main artifact is an image, a library with many models.

## 2026-12-28: second omp run, bracketed keys (branch `fix/check-key-brackets`)

- Same game, bug, criteria and model as the entry below, on a fresh clone, with the `start_game`
  wording. omp called `start_game` five times and did not run Godot from its shell.
- It printed `APOLLO-CHECK [key] ok`, copying the brackets of the list it was given, so nothing
  counted. The pattern now accepts brackets and the task message says to leave them out.
- Its first three runs failed on parse errors in its own test, which blocked the branch; it stopped
  and said so. After "let agents try again" its tests passed. The real save was unchanged.
- The fix was checked by running that branch's tests again; no model was run after it.

## 2026-12-28: staying signed in (branch `feat/stay-signed-in`)

- `GET /api/auth/status` renews the session row and cookie (`SESSION_TTL` 400 days). Signing out
  and a password reset still end sessions.
- Checked on macOS: server tests and ruff. Not checked in a browser.
- Changes template files (`auth/service.py`, `api/auth.py`, `test_auth.py`); not ported to
  `prometheus-shadcn`.

## 2026-12-28: script errors that hang a run (branch `fix/godot-script-error-hang`)

- `play._wait`: tests, simulations and editor scripts are stopped after a script error and
  `QUIET_AFTER_ERROR` (30 s) of silence. A run that reports an error and then works silently for
  longer is stopped too. Play and export are not watched.
- Checked on macOS: server tests and ruff; a hanging test script with real Godot 4.7.2.

## 2026-12-28: criteria checks tried with omp on Kilo (branch `fix/run-tests-in-apollo`)

- One run: `omp` 19.8.14 with `kilo/kilo-auto/free` through Apollo's chat API, on a scratch clone
  of Dungeon Heart (`feat/export-presets`) with a planted bug (selling refunded half the base
  price) and three criteria. Permission requests were answered by Claude.
- It fixed the bug and wrote a check for each criterion with the right keys; all three passed in
  Apollo's run. With the bug put back, the refund check failed. The real save was unchanged.
- It ran Godot from its shell, though `start_game` was in its tool list, so the page showed "not
  checked" until the tests were run in Apollo. The task message, `start_game` and the gameplay
  role now say to use `start_game`. **Not rerun**, so not known whether a model follows it.
- One check asserted less than its criterion (removal, not building on the cell again).
- 10 of 64 tool calls were edits omp rejected as malformed.
- One easy bug, one run: not a measure of the model.

## 2026-12-28: claude-agent-acp from the app (branch `feat/install-agent-adapter`)

- `tools/core/claude_acp_setup.py`, pinned in `tools/core/locks/claude-acp/`; installed in
  `~/apollo/engines/claude-agent-acp` (`APOLLO_CLAUDE_ACP_DIR`). The server adds its `.bin` to the
  end of `PATH` (`features/studio.py`), so a person's own install still wins.
- To update it: change `VERSION` and `package.json`, then
  `npm install --package-lock-only --ignore-scripts` in the lock folder.
- Checked on macOS arm64: server and pipeline tests; installed through the app's install route;
  Apollo's launcher started it and it answered the protocol handshake.
- Not verified: a chat with a model through it (Claude tokens are not spent on checks), removing
  the real install, Windows (`.cmd` shim), Linux.
- Real agent runs for checks: Kilo's auto free model, through omp or opencode2.

## 2026-12-28: acceptance criteria that run (branch `feat/runnable-criteria`)

- A test prints `APOLLO-CHECK <key> ok|fail`; the key is made from the criterion's words. See
  `GAME_STUDIO.md`, "Acceptance criteria that run". States are kept with the test result
  (`results.json`), not in `tasks.json`.
- Checked on macOS: server tests and ruff, web lint, i18n, typecheck and build; the three states
  with real Godot 4.7.2, sandboxed; the review page and merge dialog in headless Chromium.
- Not verified: a real agent writing checks, npm, Unity and Unreal test output, Windows, Linux.
- Seen, unchanged: a Godot test script that stops on a script error before `quit` runs until the
  600 s test timeout.
- Not ported to `prometheus-shadcn`: nothing here touches template files.

## 2026-12-28: OpenCode drew no `show_ui` (branch `fix/opencode-show-ui`)

- OpenCode 2 reaches MCP tools through `execute` (Code Mode), so the chat never saw `show_ui` by
  name. `opencode_search.js` now sets `codemode = false` on the app's server only; its tools are
  listed to the model directly (more context per request).
- `external.add_search_tool` is now `add_opencode_plugin`.
- Template files changed (`assistant/external.py`, `opencode_search.js`): port to
  `prometheus-shadcn`.
- Checked with OpenCode 2.6.7 on Kilo auto free and a stand-in MCP server: `execute` before,
  `apollo_show_ui` after. Not clicked through in the web app.

## 2026-12-28: partial interface updates (branch `feat/ui-updates`)

- `show_ui(change=, blocks=, remove=)`, blocks have ids. Merged the same way in two places:
  `studio/agent_ui.applied` (checks ids, tells the model them) and
  `packages/assistant/src/surfaces.ts` (draws). Change one, change the other.
- External agents bring no history over MCP, so their changes aren't checked on the server.
- qwen3:8b (Ollama, 16k window): uses `change` once the tool result says how, but resends the
  unchanged blocks too and often forgets ids (sent back). At Ollama's 4096 default the prompt
  (about 13k tokens) is cut off and tool calls are junk.
- Not verified: a larger model, external agents. Not ported to `prometheus-shadcn` yet.

## 2026-12-28: a game team, task order, repair limit, first benchmark (branch `feat/agent-team`)

- `studio/team.py` and `studio/roles/`; specialists are `pydantic_ai_harness` subagents with
  `forward_deferred_calls`, so their calls get Approve cards. See `GAME_STUDIO.md`, "The team".
- Tasks have `role` and `depends_on` (compatible fields of `apollo.tasks/1`). Three failed test
  runs in a row block a branch for agents (`builds.json`, not the game's files).
- Checked on macOS: server and pipeline tests, web checks and build, headless Chromium. A real
  model (`qwen3:8b`) delegated to the writer and, approved, saved the page. On its first try the
  writer saved nothing and the lead said it had; the instructions were tightened and one retry
  worked, so expect this from small models.
- Planted-bug benchmark, one run, on a throwaway clone of Dungeon Heart (selling an upgraded trap
  refunded only the base price; the game's tests did not cover it). A fresh Claude subagent, given
  the role, task and criteria, fixed it and added a test (2 test runs, the first failing as
  expected); merged, tests passed, macOS export made and started headless; the real save's checksum
  was unchanged. Limits: the agent edited files itself and ran tests through a script standing in
  for the person, not Apollo's chat or MCP; the criterion stated the broken rule; nobody played it.
- Not verified: specialists running the game or editor scripts with a real model, outside agents
  using the team, a game's own role file in a chat, Windows, Linux.
- Sandbox (`packages/pipeline/tools/core/sandbox.py`, macOS): see `SECURITY.md`, "What an agent
  writes and Apollo runs". Checked with real Blender 5.3 and Godot 4.7.2: hostile scripts are
  refused; ordinary build scripts render; Dungeon Heart's tests and an editor script pass in it.
  Not checked: a real agent building a model in it, `get_polyhaven` against the real site.
- `tileset-2d` and `texture-pbr` (`surfaces.py`, `surface_pipelines.py`, `PIPELINES.md` §2q).
  Checked with made-up input pictures: run through the server with both gates, loaded by Godot
  4.7.2, published into a new game and loaded there. Not checked: drawn pictures (no picture model
  was run), a real artist's sheet, how they look on screen. Their pixel tests skip without Pillow,
  so the default `python3` test run does not run them.
- Template files changed (`assistant/chat.py`, `history.py`, `api/chat.py`, `features/`,
  `tooling.py`, `packages/assistant`, i18n): port to `prometheus-shadcn`.

## 2026-12-28: planted-bug benchmark, and what it exposed (branch `fix/test-errors-and-approval-wait`)

- Benchmark: a throwaway copy of Dungeon Heart with burn damage no longer counted as fire. Claude
  Code through Apollo's chat fixed it on the first try; tests and macOS export passed after the
  merge. One easy bug, one run.
- Fixed: `SCRIPT ERROR` fails a Godot test or simulation run; Claude Code's MCP timeouts are
  raised to the reply's length (`external._TOOL_WAIT`).
- Checked on macOS: server tests and ruff; a broken script with Godot 4.7.2; Claude Code with an
  approval given after about six minutes.
- Open: Claude Code turned on Remote Control in Apollo's chat (likely the person's own setting,
  not checked); Apollo can't install `claude-agent-acp`; other agents' tool timeouts not checked;
  an agent that runs Godot itself still gets the false pass.

## 2026-12-28: acceptance criteria, and which code was tested (branch `feat/task-criteria`)

- Tasks have `criteria`; `update_task` refuses to change them while the task has a branch. This
  stops casual rewording only: an agent with file access runs with the person's rights and can
  edit `apollo/tasks.json`. An agent can also mark a task without a branch done.
- `builds.code` fingerprints what is in a folder (without Apollo's files). Results keep it, and
  each branch keeps its own newest test result.
- Checked on macOS: server and pipeline tests, web checks, Godot 4.7.2 tests on a new game, the
  Overview and Build pages in headless Chromium. Not verified: an agent using criteria, the
  criteria edit form by hand, simulate and export results, a large game, Windows, Linux.

## 2026-12-28: each Fab licence accepted at approval (branch `feat/fab-licence-per-asset`)

- Owner's decision: no one-off Fab acceptance. Approving a `download` shows that listing's licence
  and the Fab EULA, and accepts them. The download stops if the licence changed since.
- Checked on macOS: server and pipeline tests, web checks, and the dialog in headless Chromium
  with a real listing, then cancelled. Not run: an approval, so no Fab file has been downloaded.

## 2026-12-28: full loop, weak spots, Unity, editor scripts, Fab (branch `feat/full-loop`)

- Loop run with Claude Code through Apollo's chat on a new Godot game: design, three tasks built,
  tested, played and merged. Its complaints became the tools and fixes in the changelog.
- Run for real: Godot on macOS and Linux (container, virtual screen); Unity 6000.7.1f1 tests,
  build, play and editor script on a probe project; Unreal 5.9 editor script and MCP server.
- Not run: Windows; a Fab download; whether the Unity guard holds off a real mouse; the new Unreal
  pause (compiles only); the new tools inside an agent chat (they have tests, the loop ran before).
- Not done: owned or paid Fab assets; the launcher's exports; a person's playtest of Dungeon Heart.

Last updated: 2026-12-25 (Claude Code). Sections below the next one describe the app before the move and
use old paths (`backend/`, `app/`, `lib/server/`).

**Start here: `docs/PLAN_NEXT.md`** (what is next, the owner's rules, open decisions).

## 2026-12-28: a canvas beside the chat (branch `feat/ui-canvas`, on `feat/ui-stream`)

- `packages/assistant/src/canvas.tsx`, after a2ui-canvas.copilotkit.ai, on Apollo's own blocks
  (no CopilotKit or A2UI). 80rem and wider, not in the side panel. Closed stays closed
  (`localStorage`). A follow-up is a new `show_ui` call with the whole surface.
- Checked in Chromium with a scripted stand-in model. Not verified: whether real models resend the
  whole surface, Firefox, Safari.

## 2026-12-28: streamed blocks and the sandboxed page (branch `feat/ui-stream`, on `feat/ui-charts`)

- `chat._Drawn` sends the checked blocks of a `show_ui` call as they are written (`ready` in the
  tool's metadata). Plain models only; external agents send a call whole.
- `custom` block: `agent-sandbox.tsx`, ADR 0012 (accepted: WebRTC gets out, the block says so).
- Ported to `prometheus-shadcn` (branch `feat/chat-ui`), with the earlier chat changes.
- Checked on macOS, Chromium, scripted stand-in model: blocks arriving one by one; a hostile page.
- Not verified: a real model, Firefox, Safari.

## 2026-12-27: chat charts and choice chips (branch `feat/ui-charts`, on `feat/ui-layout`)

- `packages/assistant/src/agent-chart.tsx` (recharts, loaded when first used); `bars` and `line`
  take `items`, or `columns` and `rows`. Form fields of kind `choice` and `multi`.
- Template package changed (`packages/assistant`, new `recharts` dependency): port to
  `prometheus-shadcn`.
- Checked on macOS: server tests, ruff, web lint, i18n, typecheck, build; headless Chromium in
  light, dark and phone width with a scripted stand-in model; palette validator in both modes.
- Not verified: a real model using these, very long labels, many points.
- A form that was already sent shows its defaults again, not what was picked (as before).

## 2026-12-27: model pictures and chat layout (branch `feat/ui-layout`, on `feat/ui-guidance`)

- `FileGrid` draws GLB tiles with `renderShot(..., tile)`, one at a time, when first seen.
- `show_ui` blocks take `half` and `tab`; `packages/assistant/src/agent-ui.tsx` lays them out.
- Template files changed (`packages/assistant`, `packages/viewer`): port to `prometheus-shadcn`.
- Checked on macOS: server tests, ruff, web lint, i18n, typecheck, build; headless Chromium,
  wide and phone, with a scripted stand-in model and two procedural crates.
- Not verified: whether a real model uses `half` or `tab`, the tiles on the Files and Runs pages,
  large or many models, a skinned or compressed model, other browsers.

## 2026-12-27: agents and `show_ui` (branch `feat/ui-guidance`)

- oh-my-pi (19.8.14) mounted Apollo's tools as shell commands, so every call asked first, was
  named `other`, and `show_ui` drew nothing. `external.own_settings` adds `omp_settings.yml`.
- `show_ui` now sends back a block with nothing to draw, retries 3 times, and has a guide that
  chats and external agents are told (`chat.guides`, tool metadata `guide`).
- Template files changed (`assistant/external.py`, `assistant/chat.py`, `api/chat.py`): port to
  `prometheus-shadcn`.
- Checked on macOS: server tests, ruff; omp through Apollo's own command on `ollama/qwen3:8b`
  called `show_ui` directly with no approval. Not verified: omp with a cloud model after the fix
  (free limit reached), other agents, the guide with a capable model.
- `qwen3:8b`, same five requests, with and without the guide: little difference.
- Seen in screenshots, not fixed: model tiles show only an icon; every block is boxed and full
  width; bars are thin lines; a failed retry marks the reply's steps red; a form and an approval
  card can wait at once.

## 2026-12-27: Linux, and a red CI on `main` (same branch)

- CI on `main` failed after #52: `test_watching_says_what_changed_also_in_a_library_made_later`.
  A file written into a new run folder can be missed by inotify; `changes.py` now counts the new
  folder. 40 loops of the test on Linux passed.
- In a Linux container: server 211 passed, 1 skipped; pipeline OK on Python 3.11 (one test that
  fakes Windows errors on 3.13; CI uses 3.11). Playing a game on Linux or Windows is untested.

## 2026-12-27: Dungeon Heart's idea queue (game branch `feat/export-presets`, committed locally, not pushed)

- Ideas 1 to 5 built in `../worktrees/dungeon-heart-export`; its CLAUDE.md says how they work.
- `tests/run_tests.gd` checks the new rules; 20 seeded bot runs: 0 wins, step 4.2 of 10 (4.1
  before). The bot is naive, so this says little about balance.
- Seen as an agent through Apollo: dungeon change, place and upgrade. The new hero kinds were staged
  with a scratch script. Music never heard; nothing playtested by a person.
- Apollo playtests share the game's real `user://` save with the person's own play.

## 2026-12-27: Unreal pictures and input (same branch)

- `studio/unreal_capture/` is a plugin Apollo builds once per engine version and plugin source
  (`RunUAT BuildPlugin`, into `<data>/studio/unreal-capture/`) and loads with `-PLUGIN=`. Nothing is
  added to the game. Keys use Unreal names; `action` events are refused in the log.
- On macOS, Play must start `UnrealEditor.app/Contents/MacOS/UnrealEditor`: the plain program
  relaunches it, so Stop missed the game and its log stayed empty.
- A compile or plugin build that fails now ends an Unreal run (tests used to run the old build).
- Checked on macOS, UE 5.9, offscreen and in a window, a scratch C++ game with a probe: picture with
  UI, a Slate button, clicks at exact positions, a key, Stop. Input came through MCP.
- Mouse: move, press and release are separate frames, and the position is given again in the frame
  of the press, because Slate puts the pointer back on the real cursor between frames.
- Not verified: UMG in a real game, Windows, Linux, an existing Unreal project.
- A first Unreal run wrote 2 GB of shader cache (`~/Library/Application Support/Epic/.../Zen`) and
  once left the disk at 1 GB.
- An agent now has seen game pictures and played Dungeon Heart with MCP tools only (Claude Code with
  a full-control token). A playtest reads the game's real `user://` save: it showed "best: 10".

## 2026-12-27: Unreal and Unity (same branch)

- Dungeon Heart's branch also has `tests/run_tests.gd` (a bot plays 20 seeded runs in about 5 s;
  it never wins, and reaches step 4 of 10: a naive bot, not a verdict on the balance) and
  `Meta.save_path`, so tests never touch the real save.

- Checked on macOS, UE 5.9, Xcode 27.3, a new C++ game in the scratch folder: the import check on a
  cube GLB (1 mesh, 1 material), compile, the `Project.Game.Starts` test, packaging, and the
  packaged app booting with `-nullrhi`. Packaging needs `-package` or the app holds no content.
- Not verified: Windows, Linux, an existing Unreal project.
- Unity is not installed: its adapter has only run against a stand-in. Fab is not built: the plan
  requires the owner to read Fab's terms first.
- A scratch Unreal project takes 4 GB and this machine had about 9 GB free.

## 2026-12-27: design document, game tools for agents, three.js (same branch)

- `studio/design.py`, the Design page, `studio/game_tools.py`, skills `design-game`/`build-game`,
  `web_capture.mjs` and `web_template/`. `POST /projects/new-godot` is now `/projects/new-game`.
- Checked on macOS: omp (`kilo/kilo-auto/free`) through the chat ran overview, write_design,
  start_game, game_picture, game_input, stop_game on a new Godot game (that model can't see
  pictures, so no agent has described one). Real Godot with Dungeon Heart: clicks and keys chose a
  path, placed a trap, started a wave. A new web game: install, test, run, picture, build.
- Dungeon Heart branch also has a one-line change in `main.gd`: trap placement reads the click's
  position, so injected clicks and touch work.
- Not verified: web game input (`game_input` on a web game), Windows, Linux, the headed browser.

## 2026-12-27: game studio phase 4, started (branch `feat/studio-export`, on `feat/studio-play`)

- Export is a third kind of run in `studio/play.py`. Presets are read from the game's
  `export_presets.cfg`; only the file name of a preset's export path is used. A branch asks before
  it is exported: its editor plugins run.
- Dungeon Heart: local branch `feat/export-presets` (worktree `../worktrees/dungeon-heart-export`,
  uncommitted) has macOS, Windows and Linux presets, `import_etc2_astc=true` (universal macOS needs
  it), `site/.gdignore` (Godot was importing the website) and `apollo/` with the brief and the idea
  queue as six tasks. The bundle id `com.prometheanforge.dungeonheart` is a placeholder. Merge it
  before opening the game folder in Apollo, or the untracked `apollo/` will clash.
- Checked on macOS, Godot 4.7.2, a clone of the game: all three presets export, the macOS app runs
  on its own, export from the Play page works. Server tests and web checks pass.
- Not verified: the Windows and Linux builds running, export of a game with C# or plugins.

## 2026-12-27: gallery, video and tool pictures in the chat (branch `feat/chat-gallery`)

- `show_ui` has `video` and `gallery` blocks; the gallery is `FileGrid`. `ChatPart.pictures` holds
  what a tool returned as pictures; for an external agent it is kept in the result's metadata.
- Template files changed (`assistant/`, `packages/assistant`, i18n): port to `prometheus-shadcn`.
- Checked on macOS: server tests, ruff, web checks; a real omp chat (`view_model`, `show_ui`) and
  the page in headless Chromium with a throwaway game.
- Not verified: other agents, the pictures with an in-app model other than the test one, Windows,
  Linux.
- Found, not changed: omp sometimes calls app tools through its `eval` tool. The chat then shows
  only `eval`: no `show_ui` blocks and no pictures.

## 2026-12-27: game studio phase 3 (branch `feat/studio-play`, on `feat/studio-build`)

- `studio/play.py` (one run per server, log in `<data dir>/studio/play/`), `godot_capture.gd`,
  Play page, notes in `tasks.json` with pictures in the project's `apollo/shots/`.
- `.godot` joined `builds.OURS`. A run imports first, so Godot's new `.uid`/`.import` files can
  appear in a branch's diff, and a branch that gained files asks again before its next run.
- Checked on macOS, throwaway game, Godot 4.7.2 and omp: typo seen in a picture, noted, built,
  re-run from the branch, merged; a passing and a failing test run. Server and pipeline tests, web
  checks.
- Not verified: Dungeon Heart, a game with tests of its own, Windows, Linux, a game that takes
  longer than 15 s to give a picture.

## 2026-12-27: game studio phase 2 (branch `feat/studio-build`, on `feat/studio-project-engine`)

- `studio/builds.py`: one worktree per task in `<data dir>/studio/worktrees/`, records in
  `studio/builds.json`. Apollo's git calls turn hooks off, so the game's own hooks don't run either.
- Template files changed (`workspace.py`, `assistant/external.py`: a chat can have its own folder):
  port to `prometheus-shadcn`.
- Checked on macOS: server and pipeline tests, web checks, and one real run with omp
  (`kilo/kilo-auto/free`) on a new Godot game: edit, review, merge, Godot 4.7.2 opens it.
- Not verified: other agents, Dungeon Heart, a repository with LFS or submodules, Windows, Linux.
- Not done: godot-mcp download; the question before first running a changed branch (phase 3).
- The working copy is not a sandbox. A plain model in a task chat cannot edit files.

## 2026-12-27: game studio phases 0 and 1 (branch `feat/studio-project-engine`)

- `engines.detect` + `asset engine` record the engine in `apollo/project.json`; `studio/overview.py`
  keeps `apollo/brief.md` and `apollo/tasks.json`; Overview cards; sidebar areas.
- `GAME_STUDIO.md` now lists what already exists and must not be replaced by later phases.
- Template files changed (`components/nav-main.tsx`, `features/types.ts`, `features/assistant.ts`):
  port to `prometheus-shadcn`.
- Checked on macOS: pipeline and server tests, ruff, web lint, i18n, typecheck, build; headless
  Chromium with a throwaway server and a stand-in Godot folder. Dungeon Heart detects as Godot 4.7
  (read only, not opened). Unreal, Unity and three.js were checked with stand-in files only.
- Not done: no Play area until phase 3; the Overview shows no build or test result.

## 2026-12-27: front view drawn from the concept (branch `feat/front-view`)

- `prop-3d-from-brief`: `concept → cutout → front → front-cutout → right, back → source`
  (`image.draw-front`, `providers/back_view.py`). The concept is no longer a view of the mesh.
- Real run on macOS (FLUX.2 Klein 4B, one chest, `crate-front-view-52bf97`): the model is solid where
  the concept-as-front one was broken. Open: the drawn back repeats the front, and the drawn side
  keeps the front's width, so the chest came out nearly square with a latch on several faces.

## 2026-12-27: agents build with scripts, Blender MCP removed (branch `feat/blender-build-scripts`)

- `run_build_script` runs an agent's script in a background Blender and keeps it in the asset's
  `scripts/` folder (ADR 0011, `tools/core/build_scripts.py`).
- Template files changed (`tooling.changes`, `mcp_server.py`, `core_tools.py`, `assistant/`): port
  to `prometheus-shadcn`. `LocalMcp` stays there, now unused by Apollo.
- An installed `~/apollo/engines/blender-mcp` and Blender's `mcp` add-on are no longer used and are
  not removed by Apollo.
- Checked: server, pipeline and web checks; three scripts against a real Blender.
- Not verified: an agent building a model with the tool; the live preview in a browser.

## 2026-12-27: Apollo's tools, MCP servers and skills for every agent (branch `feat/agent-apollo-tools`)

- `mcp_server.Bridge`: per-reply tools behind the chat's Approve card. `api/agent.py` and
  `/settings/agent/` for skills and notes; `instructions` and `disabled_skills` in AI settings.
- Template files changed (`assistant/`, `mcp_server.py`, settings UI): port to `prometheus-shadcn`.
- Checked: server and web checks, the page in headless Chromium, and a real OpenCode chat calling
  an MCP server's tool, approved after 100 s.
- Not verified: other agents, an HTTP MCP server, `run_pipeline` from an external agent.

## 2026-12-27: OpenCode's media tools removed (branch `fix/opencode-image-tool`)

- The plugin in `opencode_search.js` also removes `generate_image` and `generate_video`; `propose_run`'s description
  says to draw concepts with `prop-3d-from-brief`.
- Checked: server and pipeline tests, and OpenCode 2.6.7 with and without the removal.
- Not verified: a concept run proposed from an OpenCode chat.

## 2026-12-27: last picked chat model (branch `feat/remember-chat-model`)

- `packages/assistant/src/last-model.ts` keeps the picked model in `localStorage`. These are
  template files, so port it to `prometheus-shadcn` with the other package changes.
- Checked: web lint, i18n, typecheck, build; headless Chromium with a throwaway server and a faked
  model list. Not verified: sending a message with a real model. Server tests not run (no change).

## 2026-12-27: i18n and viewer packages, port to the template (branch `refactor/i18n-viewer`)

- `packages/i18n` holds the translation setup and the shared languages; all studio screens now
  use `app-locales/en.json` (`studio.*`). No other language was translated for them.
- `packages/viewer` holds the GLB viewer. Plain selects, ranges, checkboxes and tables are shadcn.
- Port to `prometheus-shadcn` is on its branch `feat/reusable-packages`. Next: once it is merged,
  run `update-app` here.
- Checked: web checks, server tests, headless Chromium (screens, viewer with a generated
  animated model). Not verified: a real model or agent, the container build.

## 2026-12-27: reusable packages (branch `refactor/packages`, on top of `feat/chat-ai-elements`)

- `packages/chat` and `packages/assistant` (see `packages/README.md`); highlighter moved to `ui`.
  Features have a new `overlays` slot, so the app layout no longer imports `studio/`.
- Next: port `ui`, `chat`, `assistant` and the server changes to `prometheus-shadcn`, then run
  `update-app` here. Not done: the 3D viewer as a package, native selects and sliders.
- Checked: web checks, headless Chromium with a faked conversation. Not verified: a real model,
  the container build.

## 2026-12-27: chat split into AI Elements patterns (branch `feat/chat-ai-elements`)

- `components/assistant/elements/` has one file per pattern on ui.shadcn.com/docs/ai-elements (21),
  `parts/` draws message parts, `chat.tsx` holds state. Question card uses `questionnaire`;
  code blocks use the official Shiki highlighter. `input-group` and `item` were updated to upstream;
  `dialog` keeps our translated "Close". Model Selector stays a Combobox so models can be searched.
- Checked: web and server checks, headless Chromium with a faked conversation (questions and
  approval payload, side panel, no console errors).
- Not verified: a streaming reply from a real model or agent, the queue, attachments, dark mode.

## 2026-12-27: questions from external agents (branch `feat/agent-questions`)

- ACP form elicitation -> the chat's question card (`assistant/questions.py`, `external.py`).
  Forms only; URL requests are declined. Automations declare no support, as nobody is there.
- Checked: server and web checks, a headless browser run with `tests/fake_agent.py`, and one real
  omp 19.8.14 question (`kilo/kilo-auto/free`) asked and answered. Claude Code, Codex and
  opencode were not tried.
- A secret typed into an agent's question goes to that agent and is kept in the chat.

## 2026-12-27: agent preview and chat rebuild (branch `feat/agent-preview`)

- `studio/{preview,agent_ui}.py`, `components/studio/{live-preview,asset-files,agent-ui}.tsx`,
  `components/assistant/*`. The assistant's template files were changed (owner asked for the new
  chat), so a template update will conflict with them; worth moving upstream.
- Checked: server tests, web checks, headless Chromium with a scripted fake model and throwaway
  data, and the viewport capture against Blender 5.3 on macOS.
- Not verified: a real model (does it use `show_ui` well?), an external agent, web search sources,
  the Stop button and queue after a failure, Blender capture on Windows and Linux. An external
  agent's plan and running output are tested against `tests/fake_agent.py` only.
- Gaps: a reply's rating is stored with the chat and nothing reads it yet; the plan is not rolled
  back by a checkpoint; only external agents send a command's output while it runs; the model
  picker is Apollo's own; Blender's splash covers the view until clicked; new strings are English
  only.

## 2026-12-27: change events instead of polling (branch `feat/live-events`)

- `studio/changes.py` watches the run records and the project library (`watchfiles`) and names
  topics; `/page/commands` sends them as `change`; `web/lib/studio/live.ts` maps paths to topics.
  A new polled path needs a topic in `topicsFor`, or it stays on its timer. SSE, not WebSockets.
- Checked on macOS, headless Chromium, throwaway data: disk edits, a simulated busy run, a server
  restart, hidden tabs (with a faked clock). Not verified: a real pipeline run, Windows, Linux, a
  network drive (the 60 s safety load covers missed events), a real browser's hidden-tab throttling.
- Still polled: connected tools, files, automation, a running assistant chat.

## 2026-12-27: New asset defaults to the assistant (branch `feat/new-asset-agent-default`)

- `assets/new`: 3D categories start in assistant mode; a new version still uses pipelines.
- Not verified: an assistant actually building the model from that page.

## 2026-12-27: assistant side panel (branch `feat/assistant-panel`)

- `components/assistant/panel.tsx`; features can now give `panels` (`app/(app)/layout.tsx`). These are
  template files, so a template update can conflict with them.
- Checked in headless Chromium on a throwaway database: open, close, page changes, reload, chat
  switch and delete, three widths. Not verified: a reply from a model in the panel.

## 2026-12-26: the missing Kiln features (branch `feat/kiln-gaps`)

- Asset chats (`studio/conversations.py`), pins on bones, `max_texture` for the web export, USDZ
  check (`tools/core/usd_check_setup.py`).
- Checked on macOS in headless Chrome with a throwaway data folder. Not verified: a model replying
  in an asset chat, the cost line with real priced chats, installing usd-core from the page,
  Windows and Linux.
- `apps/web/components/assistant/chat.tsx` (a template file) now reads `?chat=`.

## 2026-12-26: Blender MCP, KTX2/meshopt, validator (branch `feat/blender-mcp`)

- Owner decisions: agents make and change models only through Blender MCP, without approval (ADR
  0010); Apollo opens Blender when it is not serving. The app's own script buttons are unchanged.
- Verified on macOS: install, `blender open`, a call through the server. Not verified: a whole
  build by an agent, the validator's download, Windows and Linux.
- The server is Blender Lab's v1.0.3 (not the community one, removed at the owner's request,
  also from this Mac). The assistant and ACP agents are given it (`studio/blender.py`).
- Gaps: imports from Blender are licence unknown; any admin who chats can run code on the host.

## 2026-12-26: full blender-kiln parity (branch `feat/kiln-complete`)

- What is ported, what is not and how each was checked: the tables in `docs/KILN_PARITY.md`.
- New code: `studio/page*.py` (agent control of the page, one server process only),
  `tools/core/{batch,quality}.py`, rig and motion scripts in `tools/kiln/`, skill `animate-asset`.
- Checked in Chrome and with omp on a throwaway project: a stool and a swinging sign.
- Not verified: a phone, UniMate, a real auto-rig, drag and drop, fix scripts, a batch run,
  Windows and Linux. New studio strings are English only.

## 2026-12-26: live view, phone, marketplaces, Hugging Face (branch `feat/kiln-phone-market`)

- Stacked on `feat/kiln-full-parity`. What is proven and what is not: the table in
  `docs/KILN_PARITY.md`. Chosen by the owner from the list of what was left.
- Code: `tools/core/{market,gradio}.py`, `providers/huggingface.py`, pipeline `market-3d`,
  `studio/{phone,qr,market_keys}.py`.
- Seen in Chrome: marketplace search, the download approval card, the phone dialog (port closed
  with it), the key cards. Over the running server: the whole marketplace approval path up to the
  download, live views during a run, the phone page and files.
- omp ran again on the final code and built a stool from the skills. The owner accepts omp as
  enough; other agents are untried. One PR, #26 to `main`, replaces #22 and #25.
- Not verified: a phone, a marketplace download, a finished TRELLIS run, the live view as drawn on
  screen, Windows and Linux.

## 2026-12-26: game studio plan (branch `docs/game-studio`)

- ADR 0009 and `docs/GAME_STUDIO.md`; nothing built. Unreal and Fab facts come from reading the
  UE 5.9 files and web pages: no editor was started.
- Not read (refused): the Unreal EULA and Fab's current terms.

## 2026-12-26: the rest of blender-kiln (branch `feat/kiln-full-parity`, on `fix/change-feedback`)

- `tools/kiln/` (scripts copied from blender-kiln 3.0.0), `tools/core/{outputs,finishes,polyhaven,
  threemf}.py`, `packages/pipeline/skills/`. The list of what is and is not ported is in
  `docs/KILN_PARITY.md`.
- Verified on macOS arm64 with Blender 5.3: pipeline and server tests, ruff, web lint, i18n,
  typecheck and build; in Chrome: import from the project, pinned note with screenshot, renders,
  UV and print checks, STL and FBX downloads, a finish and its switcher; a script over MCP that
  listed and read skills, created a model, was refused approval, and got the renders after a
  person approved.
- Real agent: Apollo's assistant with `qwen3:8b` created an asset and queued a model script, but
  did not read the skills and made up texture ids. Scripts that do not parse are now refused.
- A fresh Claude sub-agent, with only the MCP server (a small script as its client), followed the
  skills through create, review and one change. Its findings are fixed (script log, the second gate,
  error reasons, manifest size, lineage, view order); the fixes were not run past an agent again.
- omp 19.8.14 with `kilo/kilo-auto/free` and its own MCP client (full-control token) built a
  bucket: read the skills, fixed two Blender errors from the script log, made one change, approved
  nothing. The model could not see images. Its findings are fixed.
- Not verified: Claude Code, Codex or opencode as the harness, a Poly Haven download, the Duplicate, photo
  projection, LODs and web copy buttons in the browser, FBX/USDZ in the programs they are for, a
  printed part, Windows and Linux.

## 2026-12-26: first real agent on the change loop (branch `fix/change-feedback`)

- Apollo's assistant with `qwen3:8b` on Ollama (macOS, 16 GB), one note ("30% taller, keep the
  width"), three tries. It called `list_notes` and `change_model` by itself each time and **never
  produced a working change**: it looked objects up by a guessed name, asked for a version that
  does not exist, then picked the failed one. The first script failed in Blender; the other two
  calls never ran a script.
- Fixed from it: the script's error reaches the person and the agent. Not seen with a real model:
  whether one corrects itself from that error.
- Not tried: a larger local model, a hosted model, outside agents. External ACP agents in Apollo's
  chat get only the read tools, so they cannot call `change_model` there.

## 2026-12-26: the change loop (branch `feat/change-loop`)

- `tools/core/notes.py` (a note's state is read from the versions made for it), pipeline `change-3d`,
  `blender_scripts/apply_change.py`, `components/studio/change-notes.tsx`.
- The script gate is the stage id `change`: `api.decide_gate` and `commands.build_args` keep tokens
  and the command runner from approving it. An agent with its own shell on the server is not held
  back by either.
- Verified on macOS arm64, Blender 5.3: pipeline and server tests, ruff, web lint, i18n, typecheck,
  build; a procedural barrel changed from the command line and, in Chrome, pin, script card,
  approval, before and after.
- Not verified: a model writing the script (assistant or outside agent), Windows, Linux, a model
  that was imported or generated.
- Open: screenshots on notes, rigged characters, prop sheets. The disclosure counts every change
  script as AI, whoever wrote it. A script's licence record is Blender's: one that brought in
  outside files would not be noticed.

## 2026-12-26: asset workspace (branch `feat/asset-workspace`, on top of apollo#19)

- `lib/studio/three-view.ts` (scene, shading, views) and `components/studio/glb-view.tsx`. The Draco
  decoder is in `apps/web/public/draco`: copy it again when three.js is updated.
- Verified in Chrome with a Draco, rigged, animated test model: loading, compare (slider, side by
  side), clay, size, bones. Not verified: meshopt, spot fix picking after the rewrite, a real asset.

## 2026-12-26: projects are folders (branch `feat/project-folders`)

- ADR 0008. Plan for the rest: `docs/KILN_PARITY.md`.
- Publishing (`tools/core/publish.py`, `asset publish`) copies a package into the game folder.
  Not tried in a real engine project.
- Each tab sends `?project=`; agents, the assistant and MCP calls without it use the last opened.
- `PUT /api/studio/projects/{name}` is gone: `POST /api/studio/projects/open` replaces it.
- Verified on macOS arm64: pipeline tests, server ruff and pytest, web lint, i18n, typecheck and
  build; open folder, switch and publish in Chrome with a stand-in package.
- Not verified: a real pipeline run to publish, any engine, Windows, Linux, Docker, the library
  import in the browser, an outside agent in a project folder.
- Open: adding model files already in the folder as assets. The Models page still reads the global
  `source-assets/models`.

## 2026-12-26: parity finished, AssetFurnace removed (branch `feat/finish-parity`)

- Worktree: `../worktrees/apollo-finish-parity`. What was and was not ported:
  `FEATURE_PARITY.md` "Finished"; how it works: PIPELINES §2o and §2p. Licence limits are now
  warnings the user approves (`AGENTS.md` rule 4, ADR 0004).
- Verified on macOS arm64: pipeline and server tests, ruff, web lint/typecheck/build; a barrel run
  with quads, baked levels, web copies and a Godot check; a SkinTokens rig with walk, then moved
  joints; the pinned gltfpack; headless Blender helpers on Blender 5.3; an add-on installed and run
  as a prop; the add-on and approval screens in headless Chromium.
- Not verified: any weights of Stable Fast 3D, Hunyuan3D, Qwen-Image or FLUX.2 on stable-diffusion.cpp;
  live Blender helpers; Windows, Linux, NVIDIA, AMD.
- `~/assetfurnace` was deleted on 2026-12-26 with the owner's approval. Apollo had no links into it;
  its model files were hard links and stay. Upstream: github.com/Bingeljell/image-to-3dlab, `019edc4`.

## 2026-12-26: Models & tools page (branch `feat/models-and-tools`)

- "Providers" is now "Models & tools" at `/tools/`; `/providers/` forwards in the browser. Tabs:
  Engines, Downloads, Apps. The API routes and code still say "providers".
- `studio/connected.py` lists only apps to start or open; models and tools belong to the pipeline.
- Verified on macOS arm64: web lint/i18n/typecheck/build, server pytest and ruff, pipeline tests, and
  the redirect and Apps tab in headless Chromium against a temporary data folder.

## 2026-12-26: rights of imported files (branch `fix/import-rights`)

- A declared `not-applicable` or `commercial-clear` is recorded as `conditional`, "declared by the
  user, not verified". Only brush masks Apollo makes stay `not-applicable` (`made_in_apollo`).
- Every form that asks for a licence also takes a note. Unused concept-image licence removed.
- Decided by the owner: blocked licences stay warnings; packaging and export are not stopped.
- Versions made before this keep their old records.
- Verified on macOS arm64: pipeline tests, server ruff and pytest. Not tried in the browser.

## 2026-12-26: interrupted runs (branch `feat/recover-jobs`)

- How it works: ARCHITECTURE, the paragraph on runs (`studio/runs.py`, `tools/lib/runjob.py`).
- Verified on macOS arm64: server pytest and ruff, pipeline tests, and a real procedural crate run
  killed with SIGKILL and with SIGTERM, then finished by a new process.
- Not verified: a real reboot, Windows, Linux, the VS Code `subProcess` setting. No web code changed.
- Not done: benchmark and validate runs are not queued again.
- The version lock is an operating-system lock (`tools/core/storage.py`). A run started by older
  code holds none, so let runs finish before updating.
- Tried in Docker Compose: a restart mid-run queued the run again. The image has no FFmpeg, Blender
  or Godot.
- Decided by the owner: keep this runner, no Redis or job library.

## 2026-12-26: pipeline interpreter (branch `fix/pipeline-python`)

- The server runs the pipeline with its own Python, not `python3` from `PATH`, and logs why a studio
  request was refused.
- Verified on macOS arm64: ruff, server pytest, both failing commands with `/usr/bin` first on `PATH`.
- Not confirmed: that Apple's Python 3.9 caused the 400s the owner saw; their server's log did not say.

## 2026-12-25 (latest): progress of pipeline runs (branch `feat/job-progress`)

- Worktree: `../worktrees/apollo-job-progress`. How it works: PIPELINES "Progress and time estimates".
- Verified on macOS arm64: pipeline and server tests, ruff, web lint/i18n/typecheck/build, and one
  real Pixal3D prop run watched in the browser. FLUX step output was checked on saved log formats only.
  Not tried: Windows, Linux, TRELLIS.2.
- Three real runs of the same barrel picture: the mesh stage took 36, 29 and 30 min against about 7 usual.
  Its high-resolution shape steps took 816, 822 and 850 s, so the object is most likely heavy for the
  engine; memory (16 GB Mac, swap high in all) may explain the slower texture steps of the first.
- The estimate is therefore weak for mesh generation: past times cannot tell a light object from a heavy
  one. The "at least" floor from the engine's own time never exceeded the true remainder in the second
  and third runs, and was often well short of it.
- In the first two runs the bar, filled by time, stopped for about 20 min. It now follows the engine's
  parts and steps. In the third run it never went back and stood still for 156 s at most; it ran up to
  about 13 points ahead of the time actually spent early on and 8 behind near the end. That run was
  checked through the API's data, not on screen.
- Not done: a wait estimate for queued runs; step output from Pixel Match and the Blender scripts.

## 2026-12-25: full control over MCP (branch `feat/mcp-full-control`)

- Decision 0007; worktree `../worktrees/apollo-mcp-full-control`.
- Verified on macOS arm64: server pytest, web lint/i18n/typecheck/build, and an MCP round trip with
  the real pipeline (create, plan, upload, run a command, read its log, delete).
- Not verified: a real agent program as the client; the new checkbox in a browser.
- Not done: the chat's external agents still get a read-only token.

## 2026-12-25: feature parity, phases 1 to 4 (branch `feat/feature-parity`)

- Plan and status: `docs/FEATURE_PARITY.md`. Worktree: `../worktrees/apollo-feature-parity`.
- Engine for this Mac: `~/apollo/engines/pixal3d.cpp` (built by `tools.core.pixal3d_setup`; the
  weights were hard links to AssetFurnace's, and stayed when it was deleted).
- Verified on macOS arm64: pipeline and server tests, ruff, a real Pixal3D run.
- Not verified: web checks (no web code changed), setup from a fresh download, Windows, Linux.
- Phases 1-3 are committed (not pushed). Phase 4 started: Pixel Match. See `docs/FEATURE_PARITY.md`.
  Front + back added.
  Four views and spot fix added.
  Picture brush added.
  Skins done (PIPELINES §2h). Phase 5: TRELLIS.2, the model manager and Roblox export (PIPELINES §2i; checked in Blender, not imported into Roblox Studio, which is not on this Mac).
  Hunyuan3D opt-in (PIPELINES §2j): no weights, port or environments were downloaded. This Mac's
  timezone is Europe/Lisbon; do not run it here unless the owner says they are outside the territory
  the licence excludes.
  Quadrupeds done (PIPELINES §2k): one real dog, Godot check passed. Not tried: a cat or other shape,
  a front-on picture, a skin of an animal.
  Real skin run (two-view rigged character, macOS): mesh, weights and motions byte-identical, Godot
  check passed. Not tried: a skin of a prop, of a one-view model or of a spot-fixed version. Still open from phase 2: retopology and
  LOD normal maps.
  Hero face done (PIPELINES §2l): one real run passed validation; the collar join is ragged.
  Neck cut by hand is done (`neck_cut`, `graft_version`); a skin-to-shirt jagged edge remains.
  Models and dependencies installs system programs (brew/winget), the AI environment and
  blender-kiln (`tools/core/system_packages.py`, `kiln_setup.py`). No package-manager install was
  run (everything is already on this Mac); winget and Linux are untested.
  2D sprites done (PIPELINES §2m): pixel grid recovery, XPixel redraw, SVG, parts for animation.
  Owner's rule for parts: make the whole picture first and draw each part whole from it; never cut
  parts out of it. Next there: parts for pixel art, then rig/walk cycles. Music/SFX,
  textures and VFX have no pipeline yet. `Limbicnation/pixel-art-lora` was tried and not used (no
  closer to a real grid than plain FLUX on three prompts); it is still in the Hugging Face cache.
- `apollo_check.gd` logs `!is_inside_tree()` on every Godot check (older than this work).

## 2026-12-25 (later): browser test pass and fixes (not committed)

- Drove the built app with headless Playwright against a scratch `HOME` and data folder; fixes are
  in `CHANGELOG.md`. Checks green on macOS arm64: web lint/i18n/typecheck/build, server ruff and
  pytest, pipeline unittest.
- `prop-3d-from-brief` run for real from the CLI with cached weights (FLUX 24 s, BiRefNet 9 s,
  Pixal3D 1958 s). Its mesh came out crumpled by decimation; with `rebuild.py` the same raw mesh
  imports to a clean 20k-triangle `exported` version (process 29 s). `upright.py`
  corrects the barrel's 22.5 degree lean. Irregular shapes (the procedural rock at seed 7) can be
  tilted by it; `upright=no` turns it off. Only one real AI mesh has been tried.
- Not exercised: assistant with a model, MCP, a live Kiln Studio, Meshy (remote resume has a
  fake-provider test only), Unreal, Unity, Windows, Linux.

## 2026-12-25: moved onto prometheus-shadcn (branch `feat/prometheus-template`, not committed)

- Layout, decisions and removed features: `docs/ARCHITECTURE.md` §1 and `CHANGELOG.md`.
- Verified on macOS arm64: server pytest, pipeline tests (only `RealCharacterRigTest` fails, it needs
  `/tmp/char_in.glb`), typecheck, build, and in a headless browser a procedural crate from brief to
  export with real Blender and Godot.
- Not verified: the Docker image, CI, external agents against a real agent program, Windows and Linux,
  Unreal/Unity, remote providers.
- Open: Apollo's page text is English only (nav labels go through i18n); no web unit tests;
  `site/` still describes the old app.

## Current state

## Session 18 (2026-12-21): Approval gates & multi-engine pipeline (+ Unity)

- **Backend:** `backend/tools/core/engines.py` (`Engine` dataclass, lazy registry `get()`,
  `engine_tail_stages()` building import check → verdict → package) now includes **Unity 6**
  alongside Godot/Unreal/generic; `backend/tools/core/providers/unity.py` (`unity-import`,
  `engine.import-check.unity`) and `backend/tools/core/validation.py`
  `validate_unity_import` added. `backend/tools/core/approvals.py` (gate state machine
  `pending / approved / rejected`, `set_approval`/`approval_state`/`pending_approvals`).
  `pipeline.py` `run()` pauses at unapproved gates with status `awaiting-approval` (exit 0, not
  a failure); `asset resume` continues once every pending gate is decided; `plan()` reports
  each gate's state. Dependency-aware skipping: when an input-producing stage is skipped
  (engine not installed), dependent optional stages (engine-check) are skipped too instead of
  failing. `pipelines.py` reworks `prop-3d` and `character-3d` to use `engines.engine_tail_stages`;
  `validate` has `approval="after"`, `package` has `approval="before"`; from-brief `source` has
  `approval="after"`.
- **CLI:** `asset approve <id> <version> <stage> --approve|--reject [--note] [--json]` and
  `asset approvals [--asset <id>|--all] [--version] [--json]`; awaiting-approval counts as completed
  (exit 0).
- **Frontend:** `lib/studio-types.ts` gains `Approval` plus `approval`/`approval_state` on
  `StageState`/`PlanRow` and `awaiting-approval`/`rejected` on `VersionStatus`; new API routes
  `POST /api/assets/[id]/approve` and `GET /api/approvals`; new `Approvals` page (`app/approvals/`),
  `ApprovalRow` component (`components/studio/approvals.tsx`), approval chips + decide buttons wired
  into the asset page stage timeline, and an "Approvals" entry (with pending count badge) in the
  sidebar.
- **Verification:** Python `test_core` + `test_regression` + provider/assets/security/pipeline
  suites 99/100 OK (single failure is pre-existing environmental `RealCharacterRigTest` needs
  `/tmp/char_in.glb`); Unity engine tail verified end-to-end (engine-import + engine-check
  skipped when Unity absent, package → `exported: True`); `tsc --noEmit` exit 0; ESLint 0
  errors on touched files; `npx vitest run` 37/37; `npx next build` exit 0.

## Next steps

1. Build approvals dashboard UI (`app/approvals/page.tsx`) — done this session.
2. Approval row component (`components/studio/approvals.tsx`) — done this session.
3. Wire approval chips/buttons into `app/assets/[id]/page.tsx` stage timeline — done this session.
4. Run `npm run typecheck && npm run lint && npx vitest run && npx next build` for frontend — pass.
5. Update `docs/PIPELINES.md`, `docs/ARCHITECTURE.md`, `docs/AGENT_HANDOFF.md`, `CHANGELOG.md` — done this session.
6. Commit everything on `feat/contract-tests`.

- **Milestone A: done.** Docs, ADRs 0001–0006.
- **Milestones B and C (the `prop-3d` vertical slice): built and verified on macOS arm64.** The owner asked
  to "restructure or redo parts of the app to match the goal", which lifted the implementation pause.
  - Core in `backend/tools/core/`: hardware, licensing, providers (+ registry), assets (library), pipeline
    (engine), pipelines (`prop-3d` definition + package stage), validation, glb reader, procs, locate, storage.
  - CLI: `hardware`, `provider`, `pipeline`, `asset` domains (see `docs/DEVELOPMENT.md` §2).
  - Web app restructured around assets: `/` Studio home, `/assets`, `/assets/new`, `/assets/[id]`,
    `/providers`; `/create` redirects. Old create wizard and quick-create removed.
  - A real crate goes brief → Blender → processing → validation → Godot import → package (`exported`) from
    both the CLI and the browser. KILN `bean` (skinned) also reaches `exported`.
- **Found and fixed while testing in the browser (session 3):** jobs ignored their argv, light jobs never
  launched, jobs never completed; new-asset page re-planned in a render loop. Viewer issues (KNOWN_ISSUES #16–18):
  `components/model-viewer-three.tsx` retired in favor of `components/studio/glb-view.tsx` (plain three.js 0.168,
  runs under React 19 without `@react-three/fiber` or `@react-three/drei`); `components/model-viewer.tsx`
  deleted (unused); `components/turntable/` removed with it.

## Session 4 (2026-12-18): thumbnails, interrupted versions, deny-list, CI

- **#19 Preview thumbnails** (KNOWN_ISSUES #19): new Blender script
  `backend/tools/core/blender_scripts/preview_thumbnail.py` renders a square transparent PNG from the processed
  mesh; `BlenderThumbnail` provider (`render.preview.png`) runs as an optional stage in `prop-3d`;
  `AssetCard` renders the thumbnail served from `/api/assets/<id>/file` with the Box icon as fallback.
- **#20 Interrupted versions** (KNOWN_ISSUES #20): `Library.interrupted()` flags a `running` version whose lock's
  owner process is gone (`_pid_alive` in `storage.py`); exposed on `asset show`/`asset list` and surfaced in the UI
  as an amber "Interrupted" badge with a Resume button. `asset resume` already recovers it.
- **#3 Licence deny-list** (KNOWN_ISSUES #10): extended `BLOCKED_MODELS` in `backend/tools/lib/licences.py` with the
  disqualified models (BRIA RMBG-2.0/rembg default, HY-Motion, AudioX,
  TangoFlux, MMAudio, Woosh, ThinkSound, F5-TTS, XTTS-v2, Higgs Audio v3, VibeVoice, IndexTTS2, YuE/YuE2,
  MoMask/MotionGPT/T2M-GPT/HumanML3D/AMASS-trained, Kimodo-SMPLX-RP, Gaea Community, Tripo/Meshy free-tier).
- **#4 CI workflow** (KNOWN_ISSUES #13): `.github/workflows/ci.yml` — GitHub Actions matrix on ubuntu/windows/macOS
  running `typecheck`, `lint`, `vitest`, `next build`, and Python unit tests.

**Note:**
- `backend/tools/core/cli.py` was accidentally truncated during this session and reconstructed; `registry` and
  `pipelines` are now in scope for `asset run|resume`/`pipeline plan`. Verified working.

## Session 16 (2026-12-20): Library source-assets root now browsable

- **Library top-level `source-assets` folder:** clicking it returned 403 “Not readable”. `resolveReadable`
  in `lib/server/paths.ts` only matched `relative.startsWith("source-assets/")`, so the bare folder name
  `source-assets` (sent by the Library breadcrumb as `dir=source-assets`) fell through to the repo-relative
  branch, resolved against `<game repo>/source-assets` (missing), returned `null` → 403. Fix: handle
  `relative === "source-assets"` directly, resolving against `sourceAssetsDir()` (`~/apollo/source-assets`,
  verified readable) and rejecting when it is missing or not a directory.
  - `lib/server/paths.ts`: added the bare-`source-assets` branch before the `source-assets/` prefix branch;
    uses `statSync` with a try/catch so a missing root returns `null` (403) rather than throwing.
  - `tests/security.test.ts`: added “allows reading the bare source-assets root folder” vitest case
    (now 10 cases).
  - `CHANGELOG.md`: Unreleased → Fixed entry.
- Verification: `npm run typecheck` exit 0; `npm run lint` 0 errors on touched files;
  `npx vitest run tests/security.test.ts` 10/10 pass; `next build` 0 errors (unchanged code path).

## Session 17 (2026-12-20): Agents screen improvements

- Agents list page (`app/agents/page.tsx`): rewritten to match the rest of the Studio —
  `useProjectUrl()` for `?project=` scoping, normal header with conversation count,
  Collapse/Compose toggle for `AgentComposer` moved out of `PageHeader` into its own
  section; each thread card shows a runner chip (Claude Code / OpenCode / omp / Hermes),
  turn count and started-ago time; delete dialog wired to `DELETE /api/threads/<id>`.
  Removed unused `Link`/`Search`/`toast` imports.
- Agent detail page (`app/agents/[id]/page.tsx`): summary strip under the header showing
  agent, role, mode, turns, started time, and a "Compare group · side by side" row when
  the thread belongs to a side-by-side comparison.
- `components/agent-composer.tsx`: accepts a `className` prop so the list page can hide it.
- Verification: `tsc --noEmit` exit 0; ESLint on touched files 0 errors; `npx vitest run`
  37/37 pass; `npx next build` Errors: 0.

## Session 2 (2026-12-18): KILN, PAGAN, SEGAN

- Owner asked to add https://kiln3d.dev/, https://pagan.top/, https://segan.top/ as backends/integrations.
  This was taken as approval for that piece only; the rest of the implementation pause still stands.
- Added `backend/tools/core/providers/textart.py` (providers `kiln3d`, `pagan`, `segan`, registered in
  `default_registry()`), `backend/tools/tests/test_textart.py` (13 tests: 6 contract, 3 real KILN builds,
  2 real PAGAN builds, 2 real SEGAN builds; pass here), Integrations entries in `lib/server/integrations.ts`,
  capability rows in INTEGRATION_CONTRACT, KNOWN_ISSUES 14–15.
- kiln-gen 0.35.0 already installed (pipx). PAGAN (pagan-gen 0.23.0) and SEGAN (segan-gen 0.17.2) now
  installed via pipx (owner OK given). Real builds verified end to end: PAGAN sprite sheet 16×16 RGBA +
  manifest; SEGAN sfx WAV + manifest.
- Not done: MCP servers for agent threads (`kiln-gen mcp --project <dir>`). It needs a decision on which
  folder each tool's project lives in (likely inside the game repo → ask first).

- gamedev-skills review: the 82 skills were already installed in the game repo. With the owner's OK:
  updated them to `47ad654` (files + `skills-lock.json`, hashes computed with the algorithm in the
  `skills` CLI README and checked against its test vectors and all 80 old entries), and rewrote the game's
  `docs/06-technical/skill-catalog.md` for Unreal. Both are uncommitted in the game repo (branch
  `atlas-clothes`, alongside the owner's own uncommitted work). In Apollo: ASSET_QUALITY §4 checks and
  roadmap D9 (Steam disclosure).

## Verification evidence (session 4, this machine)

| Check | Result |
|---|---|
| `npm run typecheck` | pass |
| `npm run lint` | exit 0 (warnings only) |
| `npx vitest run` | 21/21 |
| `npx next build` | Errors: 0 |
| Python unittest | 53 tests OK (48 original + 5 interrupted-version tests), including real Blender 5.3 + Godot 4.7.2 crate run |
| `.github/workflows/ci.yml` | valid YAML; `package-lock.json` present for `npm ci` |
| deny-list patterns | all 24 new blocked models blocked; FLUX.2-klein-4B, BiRefNet, Kokoro-82M, trellis.cpp, Pixal3D, Blender clear |

The browser test from session 3 wrote only to a scratch library, never to `~/apollo/source-assets` (the game's folder).

## Next steps (in order)

1. Done this session (owner said yes): retired `model-viewer-three.tsx` + `model-viewer.tsx` + `turntable/`,
   standardized on `glb-view.tsx` (plain three.js 0.168) under React 19.
2. C6 done: `lantern-prop-076553 v0001` → `exported` via `prop-3d` `source=image` (Pixal3D 581.74s → Blender 13.24s → Godot 8.36s;
   total 604.84s).
3. Preview thumbnails for asset cards (KNOWN_ISSUES #19) — done.
4. Showing interrupted versions (KNOWN_ISSUES #20) — done.
5. Licence deny-list (KNOWN_ISSUES #10) — done.
6. CI workflow (KNOWN_ISSUES #13) — done.
7. Commit everything; update `CHANGELOG.md` and `docs/AGENT_HANDOFF.md` (this session). — done
   (committed on `main`/`feature/improvements` at `7a8e2b6`; session-4 work incl. `7ceba15` is an
   ancestor of HEAD; working tree clean.)
8. Milestone D per `docs/ROADMAP.md`.
   - D9 Steam AI-content disclosure (roadmap D9): `backend/tools/core/disclosure.py` +
     `asset disclosure` CLI command + `test_disclosure.py` (6 tests). JSON + Markdown report;
     Pixal3D flagged generative_ai, Blender/Godot/file-import listed as deterministic tools.
     Verified against the real C6 export (`/tmp/apollo-c6-lib/lantern-prop-076553 v0001`).
   - D1 `prop-3d-from-brief` — done: `mflux-flux2` (image.generate, FLUX.2 Klein 4B, Apache-2.0),
     `birefnet` (image.remove-background, BiRefNet, MIT) providers + `prop-3d-from-brief` pipeline;
     end-to-end verified on scratch library `/tmp/d1-lib` (`d1-crate-from-brief-bf0e1d v0001`
     → exported, Godot passed, concept 26s, cutout 8.6s, Pixal3D 1030s). MFLUX flagged generative_ai.
     mflux + torch/MPS were already present in `~/.venv/mlx315/bin`; BiRefNet weights cached at
     `~/.u2net` — no new downloads needed.
   - D6 Unreal import check — done: `engine.import-check.unreal` wired into `prop-3d`,
     `prop-3d-from-brief` and `character-3d` — `engine=unreal` runs `unreal-import` then
     `_unreal_verdict`, package marked engine-verified; `validate_unreal_import` profile +
     tests added. `unreal-editor` is never started or downloaded (`not-installed` until
     `APOLLO_UNREAL` points at it).
   - Milestone E first-run setup wizard — done (session 11, no downloads): `/setup` scans the machine
  via `/api/setup/scan` (hardware + provider readiness), validates a game-repository root via
  `/api/setup/validate`, creates the project via `/api/projects`, then reports "Set up complete" and
  links to the assets library.
  - `app/api/setup/scan/route.ts`, `app/api/setup/validate/route.ts`: new setup API routes.
  - `lib/setup.ts`: pure `validateRepoRoot` (exists + is directory, `~` expansion), unit-tested.
  - `app/setup/page.tsx`: scan → repository → review → done wizard UI.
  - `components/app-sidebar.tsx`: Setup entry added to the Setup group.
  - `tests/setup.test.ts`: 6 vitest cases for `validateRepoRoot`.
  - Verified: `npm run typecheck` pass; `npm run lint` exit 0 (warnings only); `npx vitest run` 27/27;
    setup page loads and reaches "Set up complete" in a real headed browser tab against
    `http://127.0.0.1:4851/setup`.

- Milestone E regression set — done (session 11, no downloads): `backend/tools/tests/test_regression.py` with 2 pinned prop-3d runs (crate, barrel, procedural source, real Blender 5.3 + Godot 4.7.2) asserting completed/exported/validation-pass/manifest sha, plus a per-run timing baseline recorded in `test_regression.baseline.json` (2× baseline = flaky-regression flag). Skipped when Blender/Godot absent.
  - Verified: `PYTHONPATH=. python3 -m unittest tools.tests.test_regression` 2/2 OK; full suite 85 tests, only the pre-existing environmental `RealCharacterRigTest` failure.
- Milestone E benchmark command — done (session 11, no downloads): `python -m tools benchmark run <pipeline>` runs a pipeline once in a temp library and records wall time + peak child RSS; results appended to `benchmark_baseline.json`. Verified on crate (7.62 s / 829.55 MiB) and barrel (7.18 s / 830.62 MiB); measured runs added to `docs/RESEARCH/HARDWARE.md` §4.
- Milestone E upgrade guidance — done (session 11, no downloads): `python -m tools upgrade check` compares installed tool versions (node, python, blender, godot, ffmpeg) against `docs/DEVELOPMENT.md` §1 minimums; 13 unit tests for version parsing/comparison. Verified on this machine: all minimums met.
- Milestone D install contract — done (session 11, no downloads): `trellis-cpp`, `ace-step`, `comfyui`, `meshy` now expose `install_hint` and `install()` so the Providers page "Install provider" button works. `trellis-cpp`/`ace-step`/`comfyui` refuse to download (user installs externally); `meshy` is online-only — nothing to install locally, just set `MESHY_API_KEY` and opt in per run.

- Remaining D tasks need owner approval before any download: D2 (trellis.cpp ≈ 16.5 GB),
  D7 (ComfyUI), D8 (Meshy — online-only, no local install; needs your MESHY_API_KEY).

## Session 7 (2026-12-19): Milestone D — remaining providers implemented (no downloads)

- `backend/tools/core/providers/trellis.py`: `trellis-cpp` (http, `mesh.generate.from-image`),
  localhost-only server; never starts or downloads anything; `not-installed` until the server is up.
- `backend/tools/core/providers/ace_step.py`: `ace-step` (python-worker, `audio.generate.music`),
  local ACE-Step 1.5; `not-installed` until the binary/weights are present.
- `backend/tools/core/providers/ffmpeg_audio.py`: `ffmpeg-audio` (local-process, `audio.process`) —
  loudness/true peak per ASSET_QUALITY §4; `not-installed` until ffmpeg/ffprobe are on PATH.
- `backend/tools/core/providers/twod.py`: `2d` (local-process, `image.pack.atlas` + `image.check.2d`) —
  block size, palette, tile repeat, colour space; Pillow optional.
- `backend/tools/core/providers/unreal.py`: `unreal-import` (engine, `engine.import-check.unreal`).
- `backend/tools/core/providers/comfyui.py`: `comfyui` (http, localhost-only, `--offline`, no Manager,
  safetensors/GGUF only — SECURITY.md §5).
- `backend/tools/core/providers/meshy.py`: `meshy` (remote=True, per-run opt-in, MESHY_API_KEY).
- `backend/tools/core/providers/__init__.py`: all seven registered in `default_registry()`; generative_ai
  flags set for trellis-cpp, ace-step, comfyui, meshy.
- `backend/tools/core/validation.py`: `validate_2d` + `validate_audio` profiles added to `PROFILES`.
- `docs/INTEGRATION_CONTRACT.md`: pagan/segan marked verified; provider→capability map added.
- Verification: `npm run typecheck` pass; `npm run lint` exit 0; Python unittest 75 tests — 74 pass,
  1 pre-existing environmental failure (`/tmp/char_in.glb` from session 5), unrelated to this session.

## Session 6 (2026-12-19): Milestone D — PAGAN/SEGAN real-build verified (KNOWN_ISSUES #14–15)
  - `backend/tools/core/providers/textart.py`: added `TextArtCompiler._after_init` hook; `Pagan` uses it
    to create a default palette after `pagan-gen init` so `build` works (was failing E001). Updated
    PAGAN/SEGAN `requirements.evidence` from "unverified" to measured on macOS arm64; licence records
    now state the code LICENSE was read (Apache-2.0).
  - `backend/tools/tests/test_textart.py`: added `PaganBuildTest` (sprite build → PNG; refuses to run
    without a source) and `SeganBuildTest` (sfx build → WAV; FREESOUND_API_KEY scrubbed). 13 tests,
    all real where the tool is installed; all pass.
  - Verification: `npm run typecheck` pass; `npm run lint` exit 0 (warnings only); `npx vitest run`
    21/21; Python unittest 69/70 OK — the single failure (`test_core.RealCharacterRigTest`) is
    environmental (`/tmp/char_in.glb` from session 5 not present on this checkout), unrelated to this
    session's changes.

- Session 5 (2026-12-19): Milestone D — D1, D9, D5

- **D1 `prop-3d-from-brief` — done:** `mflux-flux2` (image.generate, FLUX.2 Klein 4B, Apache-2.0) +
  `birefnet` (image.remove-background, BiRefNet, MIT) providers + `prop-3d-from-brief` pipeline; end-to-end
  verified on scratch library `/tmp/d1-lib` (`d1-crate-from-brief-bf0e1d v0001` → exported, Godot passed,
  concept 26s, cutout 8.6s, Pixal3D 1030s). MFLUX flagged generative_ai. No new downloads needed (mflux +
  torch/MPS already in `~/.venv/mlx315/bin`; BiRefNet weights cached at `~/.u2net`).
  - Files: `backend/tools/core/providers/mflux.py`, `providers/birefnet.py`, `ai_scripts/birefnet_cutout.py`,
    `tools/lib/ai_defaults.py`, `pipelines.py`, `tests/test_d1.py` (4 tests).
- **D9 Steam AI-content disclosure — done:** `backend/tools/core/disclosure.py` + `asset disclosure` CLI +
  `test_disclosure.py` (6 tests). JSON + Markdown report; Pixal3D flagged generative_ai, Blender/Godot/
  file-import deterministic tools. Verified against the real C6 export.
- **D5 `character-3d` — done:** import mesh → skin-safe cleanup → Blender Rigify rig → validate → Godot
  engine check → package. No downloads (Blender 5.3 + built-in Rigify).
  - `backend/tools/core/blender_scripts/rigify_character.py`; `backend/tools/core/providers/rigify.py`
    (`blender-rigify`, `mesh.rig` capability, deterministic, not generative_ai);
    `backend/tools/core/validation.py` (`validate_character_3d`, adds required `skin.present` check);
    `backend/tools/core/pipelines.py` (`character-3d` pipeline); registered in `default_registry()`.
    `mesh.rig` capability added to `docs/INTEGRATION_CONTRACT.md`.
  - Tests: `test_core.py` — `CharacterValidationTest` (rigged passes / unrigged fails) +
    `RealCharacterRigTest` (real Blender rigify run → `exported`). All 36 tests pass.
- Verification: `npm run typecheck` pass; `npm run lint` exit 0 (warnings only); `npx vitest run` 21/21;
  Python unittest 36 tests OK (was 34 original + 2 new), including real Blender 5.3 + Godot 4.7.2.

## Session 9 (2026-12-19): Milestone E — previews and comparisons

- Asset page gains a **Compare** tab: `components/studio/version-compare.tsx` (`VersionCompare`) shows any two processed
  versions of an asset side by side, each with its GLB viewer, file size and stage/provider line, driven by two version
  pickers. Fetched on demand (full version records via `/api/assets/<id>/versions/<version>`).
  - `app/assets/[id]/page.tsx`: `Compare` tab added to the existing Tabs; controlled tab state; version records loaded on
    first open of the compare tab.
  - Verified in a real headed browser tab against the dev server at `http://127.0.0.1:4851/assets/oak-crate-compare-9ece3e`
    (two real exported versions, v0001 crate + v0002 barrel): Compare tab loads, both pickers show v0001/v0002, two side-by-side
    GLB viewers mount, "against" selector present, no console errors.

## Session 10 (2026-12-19): Milestone E — resource scheduling

- Jobs list page (`app/jobs/page.tsx`) now shows each queued heavy job's place in line ("number N in line"), matching the header's running/waiting count. Heavy work runs one job at a time; `runQueuedNow` and `cancelJob` already act on queued jobs.
  - `lib/server/jobs.ts`: `listJobs` computes `queuePosition` for queued heavy jobs (oldest first).
  - Verified in a real headed browser tab against `http://127.0.0.1:4851/jobs`: 19 queued + 1 running prop-3d runs rendered "number 1 in line" through "number 12 in line" matching "1 running, 12 waiting" (the rest completed during the page load).

## Session 12 (2026-12-19): asset deletion

- **Asset deletion** (CLI + UI): removes an asset directory and every version and artifact from the
  library. Permanent; exports copied to a game repo via `asset export --to` are untouched (Apollo never
  writes there).
  - `backend/tools/core/assets.py`: `Library.delete(asset_id)` validates the id (rejects path escape),
    raises `AssetNotFound` when missing, then `shutil.rmtree`s the asset directory.
  - `backend/tools/core/cli.py`: `asset delete` subcommand with `--yes` / `--json` flags. Requires
    `--yes` when stdin is not a TTY.
  - `backend/tools/tests/test_core.py`: `DeleteTest` (delete removes asset + all versions; unknown asset
    and escaping ids raise `AssetNotFound`). Full suite 101 tests: 100 pass, 1 pre-existing environmental
    failure (`RealCharacterRigTest` needs `/tmp/char_in.glb`), unrelated.
  - `app/api/assets/[id]/delete/route.ts`: `DELETE` handler wrapping `asset delete --yes`.
  - `app/assets/[id]/page.tsx`: destructive “Delete asset” button in the header (confirmation dialog, then redirect to the library).
  - `components/studio/asset-card.tsx`: hover “Delete” button on every asset card (confirmation dialog).
  - Typecheck (`tsc --noEmit`) exit 0; ESLint on all three files: no issues.

## Session 13 (2026-12-19): ComfyUI security hardening

- **ComfyUI hardening** (SECURITY.md §5, KNOWN_ISSUES #14 follow-up): `_enforce_hardening()` was a stub
  that recorded policy but did not enforce it. It now:
  - Loads pinned ComfyUI workflow templates from `backend/tools/core/workflows/` (only shipped
    templates may be used; user-supplied workflows are rejected)
  - Rejects any node whose `class_type` is not a ComfyUI built-in or a pinned custom node in
    `ALLOWED_CUSTOM_NODES` for that workflow
  - Rejects model inputs (ckpt_name, vae_name, control_net_name, …) that do not end in
    `.safetensors` or `.gguf` (no pickles)
  - `run()` now substitutes the prompt/seed into the template, POSTs the full workflow to
    `/prompt`, polls `/history/<id>` for completion, and downloads the output image
  - New pinned workflow template: `backend/tools/core/workflows/default.json` (text→image)
- `backend/tools/tests/test_comfyui.py`: 17 unit tests — hardening pass/reject cases, workflow
  loading/substitution, detect reachable/unreachable. All pass with mocked urllib (no ComfyUI
  server needed).
- Verification: Python suite 118 tests, 117 pass (1 pre-existing environmental failure unrelated);
  typecheck pass; lint 0 errors; vitest 27/27; next build OK.

## Session 14 (2026-12-20): contract and security tests

- **Provider contract tests** (`backend/tools/tests/test_provider_contract.py`, 15 tests): every
  registered provider has a kebab-case unique id, valid kind, non-empty name/homepage, valid
  capability fields, valid licence records (commercial-clear needs source_url + verified_on),
  `detect()` < 2 s and deterministic, and `assess()` never reports SUITABLE for a provider that is
  not installed (remote providers are EXTERNAL).
- **Pipeline engine tests** (`backend/tools/tests/test_pipeline.py`, 21 tests): DAG validation
  (duplicate ids, missing capability/builtin, forward input refs), `plan()` provider resolution,
  assessment recording, optional not-installed skip, `--allow-remote` for remote providers,
  `run()` stage execution, output checksums + parent links, completed-stage skip on resume,
  optional failure continues / non-optional failure fails, not-installed fails, builtin stages,
  level progression, retries vs idempotent=false.
- **Provenance tests** (`backend/tools/tests/test_assets.py`, 7 tests): artifact checksums recorded
  and re-verifiable, parent links across stages, licence combination worst-of, unknown stays
  unknown, version parent links on revise.
- **Security tests**: `backend/tools/tests/test_security.py` (5 tests — `APOLLO_PLUGINS` only loads
  listed `module:Class` plugins, broken/malformed plugins skipped without crashing) and
  `tests/security.test.ts` (9 vitest cases — `resolveReadable` rejects NUL/empty, `..` traversal,
  absolute paths; allows docs, tools/manifests, unreal screenshots, source-assets; rejects files
  outside allowed roots).
- Verification: Python suite 166 tests, 165 pass (1 pre-existing environmental failure unrelated);
  typecheck pass; lint 0 errors; vitest 36/36; next build OK.
- Fixed `components/job-view.tsx`: `projectFromUrl()` now guards `window` access
  (`typeof window === "undefined"`) so `/jobs/[id]` server-renders instead of crashing with
  `window is not defined` and falling back to client-only rendering.

## Session 15 (2026-12-20): asset card rework

- **Asset card** (`components/studio/asset-card.tsx`): reworked on the shadcn/ui `Card` primitives
  (dropped `Card` itself, kept `CardHeader`/`CardContent`/`CardAction`):
  - Top action bar above the thumbnail holds the select checkbox (when `onSelect` given) and the
    hover-revealed Delete trash can; both appear on hover and stop click propagation so they
    don't navigate to the asset page.
  - Card owns its own shadcn `Dialog` confirmation (“Delete …? This cannot be undone…”), so the
    trash works consistently on both `/assets` (grid) and `/` (home). `onDelete` callback tells
    the parent to remove the card from its list after a successful DELETE (`app/page.tsx` reloads
    the assets poll so recent-asset cards disappear from `/`).
  - Thumbnail renders full-bleed with a status overlay chip (`running`, `failed`, `cancelled`,
    `interrupted`) only when the version is in a meaningful non-completed state; GLB size badge
    shown only when the main artifact is a GLB.
  - Live status repeated inline under the asset name alongside the level/licence/category chips.
  - “Open GLB” button under processed GLB assets, opening the served GLB in a new tab.
  - `npm run typecheck` exit 0; `npm run lint` 0 errors on the file; `npx vitest run` 36/36;
    `next build` 0 errors.

## Blockers / approvals needed

- trellis.cpp weights (≈ 16.5 GB): owner's approval before download.
- Milestone E remaining pieces (no downloads needed; pick with the owner): first-run setup wizard, regression set and benchmarks, CI already done (KNOWN_ISSUES #13). Resource scheduling done (this session).
- **ACE-Step is NOT installed**: no `ace-step` binary, no pipx venv, no Python package. D3 audio's
  ffmpeg/ffmpeg-audio part and D4 2D (Pillow) are verified end to end with real tools (ffmpeg on PATH,
  Pillow 13.0.0) — `test_d34.py` 5 tests pass. The `audio.generate.music` ACE-Step part still needs the
  download + owner approval; no downloads happen from Apollo.

## Verified this session (session 8, 2026-12-19)

- D3 `ffmpeg-audio`: fixed loudness/true-peak parser (was matching neither ffmpeg's summary `I:` line
  nor its `Peak:` block → `_passes` always True); verified against real ffmpeg output. `test_d34.py`
  FfmpegAudioTest (detect + process) passes.
- D4 `2d`: atlas pack (`image.pack.atlas`) + 2D checks (`image.check.2d`), incl. failing block-size
  case; `test_d34.py` TwoDTest (detect, pack, check pass/fail) passes.
- Full Python suite: 80 tests, 79 pass; the single failure is pre-existing environmental
  (`RealCharacterRigTest` needs `/tmp/char_in.glb`), unrelated.
- D6 Unreal import check wired into pipelines (typecheck pass, lint exit 0, vitest 21/21): `engine=unreal`
  runs `unreal-import` then `_unreal_verdict` in `prop-3d`, `prop-3d-from-brief` and `character-3d`;
  `test_unreal_import_validation` and `test_unreal_engine_stage_runs_with_fake_provider` pass.

## Install from the UI (session 6)

Providers that are missing now show an **Install provider** button on `/providers`. Clicking it starts
a `python -m tools provider install <id>` job (live log on its job page), implemented as:
- `Provider.install_hint` + a default `Provider.install()` on the base class that raises
  `NotImplementedError` unless a subclass overrides it.
- `TextArtCompiler.install(log)` runs `pipx install <program>` for KILN/PAGAN/SEGAN.
- CLI: `python -m tools provider install <id> --json`.
- API: `POST /api/studio/providers/[id]/install` starts the job and returns its id.
- UI: `app/providers/page.tsx` renders the button only on not-installed cards and refreshes
  the provider list when done.

- PAGAN real-build test CLI: `python -m unittest tools.tests.test_textart -v` (PaganBuildTest runs
  only if `pagan-gen` is on PATH; SeganBuildTest only if `segan-gen` is).
- D5 run CLI: `python -m tools asset run <id> --pipeline character-3d --param path=<mesh.glb>
  [--param target_height_m=1.8 --param max_triangles=5000]`.
- Plan first: `python -m tools pipeline plan character-3d --param path=<mesh.glb> --json`.

## Session 17 (2026-12-20): preview.png blank bug fixed

- **Known issue: `preview.png` was always blank.** `BlenderThumbnail` (`backend/tools/core/blender.py`,
  stage `preview` in `prop-3d` / `character-3d`) wrote a valid but fully transparent 512x512 PNG (alpha 0
  everywhere, ~57 KB) and still reported success, so the fix is easy to miss.
- **Root cause:** `preview_thumbnail.py` set the camera rotation to `(cam_obj.location - center)` while the
  camera looks down its **-Z** axis; -Z then pointed *away* from the mesh, so the camera framed empty space.
- **Fix:** `(center - cam_obj.location)` (look from camera toward the mesh) in
  `backend/tools/core/blender_scripts/preview_thumbnail.py:34`.
- **Regression test:** `tools.tests.test_core.RealPreviewThumbnailTest.test_preview_has_visible_pixels`
  runs a real `prop-3d` crate and asserts the preview PNG has >5% visible (alpha>0) pixels and some
  fully opaque ones. Fails with the inverted camera (0.0% visible), passes with the fix (~20% visible).
  Verified: new test fails on the buggy script and passes after the fix; full suite has 2 pre-existing,
  unrelated failures (missing `/tmp/char_in.glb` rig test; `test_only_listed_plugins_are_loaded` plugin
  class-identity under the `-t .` discovery prefix). `npm run typecheck` passes.

## Useful facts

- Reference machine: Apple M1 Pro, 16 GB, macOS 27.3, Python 3.15.3, Node 26.14.
- Godot 4.7.2 exits 0 on failed imports: check logs and files.
- Asset library: `APOLLO_LIBRARY`, else `<source_assets>/library` (`~/apollo/source-assets/library`). Use a scratch
  `APOLLO_LIBRARY` for tests so nothing lands in the game's folder.
- Packages are installed with pnpm (`node_modules/.pnpm`); `package-lock.json` is kept in step with
  `npm install --package-lock-only --legacy-peer-deps` (npm refuses otherwise because of #17's peer conflict).
- Turbopack dev can keep a stale server module after an edit changes a function's signature: restart the dev server.
- Browser verification (see `docs/DEVELOPMENT.md` §6b): `await browser.open({name, url: "http://127.0.0.1:4851/<page>", headed: true, viewport: {width:1280, height:800}})`, then `tab.waitForUrl`, `tab.waitForText`, `tab.screenshot({fullPage:true})`, `read(shot + "?q=<question>")`, `tab.close`. Dev server runs on `PORT` (default 4851); a stale `next dev` may be on another port — check `.next/dev/logs/next-development.log` or `curl`.
- Disclosure report CLI: `python -m tools asset disclosure <id> [--version v0001] --to <dir>
  [--format both|json|md] [--json]`; wraps a single-asset report into library shape for Markdown.
- D1 run CLI: `python -m tools asset run <id> --pipeline prop-3d-from-brief --param brief="..." 
  [--param seed=1 --param image_width=512 --param image_height=512 --param image_steps=4]`.
  Plan first: `python -m tools pipeline plan prop-3d-from-brief --param brief="..." --json`.

## Session run-log template (RUNLOG-style)

Modelled on `tiagozaccaro/local-ai-agent-team-game` RUNLOG.md: every session appends a block with
wall time, session steps by tool, subagent calls, context tokens, files changed, QA evidence, and a
Totals table across sessions. Copy this block for each session:

```

## Session N (YYYY-MM-DD): one-line summary

| Metric | Value |
|---|---|
| Wall time (min) | N |
| Main-session steps | N; edit N, bash N, task N, read N |
| Subagent calls | N (name xN, name xN, ...) |
| Context at end (main session) | N tokens |
| Output / reasoning tokens (main session) | N / N |
| Result | N files changed, +N / -N; commit <sha> |

- **What landed:** ...
- **QA evidence:** ... (e.g. `python -m tools qa run ...` exit 0, `benchmark --concurrency N`,
  `pytest`/`vitest`/`tsc`/lint results)
- **Media:** ... (screenshots, clips, GLBs)

## Totals

| | R1 | R2 | ... | RN | Total |
|---|---|---|---|---|---|
| Wall time (min) | N | N | ... | N | ~N |
| Main-session steps | N | N | ... | N | N |
| Subagent calls | N | N | ... | N | N |
| Context at end | N tokens | N tokens | ... | N tokens | peak N tokens |
| Lines changed | +N/-N | +N/-N | ... | +N/-N | ~N added |
```

Keep each block under ~60 lines; link to full evidence under `qa/out/<label>/report.json` and
`benchmark_baseline.json` rather than pasting raw numbers here.

## 2026-12-26: Models page and Kiln Studio card removed (branch `feat/remove-kiln-studio`)

- blender-kiln is to be removed once all of it is in Apollo. Gone: `/models/`, `/api/studio/models`,
  `studio/models.py` and the Kiln Studio card. Old Kiln model folders are left on disk.
- `packages/pipeline/tools/kiln/` stays, and so does `~/.cache/blender-kiln/` (rig and motion weights).
- Verified on macOS arm64: web lint, i18n, typecheck, build; server ruff and pytest; pipeline tests.
  Not looked at in a browser.

## 2026-12-28: translations improved (branch `feat/i18n-completeness`)

- `apps/web/app-locales/` now has French (`fr.json`), German (`de.json`), Spanish (`es.json`),
  Portuguese-Portugal (`pt-PT.json`), Italian (`it.json`), Dutch (`nl.json`), Polish (`pl.json`),
  Russian (`ru.json`), Portuguese-Brazil (`pt-BR.json`), Ukrainian (`uk.json`), Turkish (`tr.json`),
  Japanese (`ja.json`), Korean (`ko.json`), Simplified Chinese (`zh-CN.json`), Traditional
  Chinese (`zh-TW.json`), Hindi (`hi.json`), Indonesian (`id.json`), Vietnamese (`vi.json`),
  Swedish (`sv.json`), Czech (`cs.json`) and Romanian (`ro.json`) versions of the app's 982
  strings, all registered in `apps/web/app-locales/index.ts` loaders. Previously every app string
  was English-only; missing strings fell back to English silently. All 21 app languages are done
  and validated.
- The shared i18n package (`packages/i18n`) stays ~75% translated; ~2,541 strings still fall back
  to English across the package namespaces. This is a multi-pass job — all 21 app languages are done;
  everything else is outstanding.
- Verified: `pnpm check:i18n` clean (zero problems), `tsc --noEmit` clean, eslint clean on `apps/web`.
- Not done: the package's missing keys (~22,000), a browser look.
- Follow-up: the 97 task-board and automatic-task strings added after that are translated in all 21
  languages, with the `_few`/`_many` plural forms where the language needs them. Not proofread.
  The earlier `fr.json` strings have since had their accents and grammar corrected.
