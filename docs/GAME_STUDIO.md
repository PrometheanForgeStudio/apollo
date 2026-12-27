# Game studio plan

Written 2026-12-26, checked against the code 2026-12-27. Decision:
`DECISIONS/0009-apollo-becomes-a-game-studio.md`. Phases 0 to 3, 5 and 7 are built; phase 4 is under way;
phase 8 is written but never run; phase 6 waits for the owner to read Fab's terms.

## Goal

Make a small game in Apollo from brief to exported build, without leaving Apollo except to use
the engine's editor by choice. Engines: Godot, then Unreal, three.js and Unity.

Apollo is the harness and the structured tools around the engine. What the engine decides stays
with the engine: Apollo builds the export presets and platforms the project already has, and keeps
no platform list of its own.

## What exists already: build on it, don't replace it

Checked 2026-12-27. Much of this arrived after the plan was first written.

| Already there | What it means for the phases |
|---|---|
| External agents in the chat get Apollo's tools that change things, behind the Approve card, and the admin's MCP servers and skills | Phase 2 does not need a new tool bridge. godot-mcp can be an admin MCP server |
| Agents model with `run_build_script` in a background Blender, without a card; Blender MCP is removed (ADR 0011) | Do not bring back Blender MCP or a viewport picture |
| Chat page, side panel, chats on an asset, questions from agents, live preview, change events (`studio/changes.py`) | Phases 2 and 3 show agent work and run results with these, not new views or polling |
| Pinned notes with pictures on models, and the change they start (`change-3d`) | Phase 3's notes on screenshots extend these |
| Concept and views approved before a model is made; front view drawn; New asset starts in the assistant | Asset flow stays as it is |
| Music and sound effects (`music`, `sfx` pipelines) | Phase 4's sound is already there |
| The Models page and the Kiln Studio card are removed | The Assets area is Assets and Files |
| Export targets are godot, unreal, unity and generic; a new asset defaults to godot | Detecting the engine changes neither. three.js has no export target yet |

## The app, by area

All of it inside the open project.

| Area | What it holds | Today |
|---|---|---|
| Overview | game brief, task list, engine, last build and test result | brief, tasks, engine (no build or test yet) |
| Design | game design document, page by page; tasks planned from it | built: `apollo/design/*.md` |
| Build | agents working on code and scenes, one branch per task, diff review | chat, external agents |
| Play | run the game, logs, screenshots, pinned notes, "fix this" | notes on models only |
| Assets | 3D, 2D, audio, later VFX | Assets, Files |
| Reviews, Runs, Tools | cover code and builds as well as assets | exist |

## Engine adapter

Extend `packages/pipeline/tools/core/engines.py`, which today only describes import checks.

| Operation | Godot | Unreal (5.8 and later) |
|---|---|---|
| Detect | `godot --version` | engine folders (e.g. `UE_5.9`), `Engine/Build/Build.version` |
| Create project | files written from a template | copy of a template, `.uproject` |
| Run | `godot --path <dir>` | `UnrealEditor <uproject> -game`, or `StartPIE` over MCP |
| Logs | process output | process output, `Saved/Logs` |
| Screenshot | a capture script in the running game | `CaptureEditorImage` over MCP |
| Tests | headless script runner | automation tests (`AutomationTestToolset`, or `-ExecCmds`) |
| Export | `--headless --export-release` (needs export templates) | `RunUAT BuildCookRun` |
| Agent tools | godot-mcp | Epic's Unreal MCP plugin |

Commands and flags above are to be confirmed by running them; none has been run for this plan.

## What an agent can do with a game

One set of tools for every engine (`studio/game_tools.py`), so an agent knows the game and can
try it: `game_overview` and `read_design` to read it all; `write_design`, `plan_task` and
`update_task` to design and plan; `start_game`, `export_game`, `install_packages` to run it (an
Approve card each time); `game_picture`, `game_input`, `game_log`, `stop_game` to play it. The
`design-game` and `build-game` skills say how.

Limit: Godot gives no way to tell a game where an injected mouse is, so a game that calls
`get_mouse_position()` sees the real cursor. Reading the event's position works.

## three.js and Unity

| Operation | three.js (web) | Unity |
|---|---|---|
| Detect | `package.json` depending on `three` | `ProjectSettings/ProjectVersion.txt` |
| Create project | template: Vite, three.js, rapier | `-createProject` |
| Run | dev server, opened in a browser | editor play mode over MCP, or a built player |
| Logs, screenshot, input | [Playwright](https://github.com/microsoft/playwright) | editor log; screenshot to be chosen |
| Tests | the project's test runner | `-batchmode -runTests -testResults <file>` |
| Export | the project's build script | `-batchmode -build <path>` with a build profile |
| Agent tools | Playwright MCP | [unity-mcp](https://github.com/CoplayDev/unity-mcp) (MIT) |

- **three.js** has no editor, so Apollo can show the running game in its own page. It is the one
  engine where an agent can clearly play it too (Playwright sends input). Node is installed here.
  Optional libraries for the template: postprocessing, three.quarks, Tone.js.
- **Unity** is not installed on this Mac, so none of it can be verified here yet. Its command-line
  flags are from [Unity's documentation](https://docs.unity.com/en-us/engine/current/manual/unity-editor/command-line-arguments/editor)
  (6000.7). `-quit` must not be used with `-runTests`. Unity has its own assistant package
  (`com.unity.ai.assistant`, pre-release); whether it offers MCP to outside agents was not
  confirmed. Batch mode needs an activated licence, which the user provides.
- Apollo's Unity import check is as unproven as the Unreal one.

## Unreal: C++, and Unreal Engine 6

Owner's decision: C++, not Blueprints. A
[report of 2026-11-23](https://www.gamedeveloper.com/programming/unreal-engine-6-to-remove-blueprints-and-actor-gameplay-framework-from-the-beginning)
says Epic will ship UE6 without Blueprints **and without the Actor gameplay framework**, built on
Verse and Scene Graph. Epic's own post refused the fetch. If so, UE5 C++ gameplay code written on
Actors does not carry over to UE6 as it is. The adapter targets UE 5 and C++; UE6 is a later,
separate adapter. Existing Blueprints in a project are listed as changed files, not reviewed.

## First game: Dungeon Heart

The owner's small 2D Godot game, in its own repository. It tests the code-and-play loop well. It does
not test 3D assets or Fab, so Unreal needs its own test. Its own rules on art and disclosure apply.

## Unreal: what exists

Checked on this Mac (UE 5.9.0 in `/Users/Shared/Epic Games/UE_5.9`) by reading the engine's files.
The editor was not started.

- **Epic ships an MCP server**, the "Unreal MCP" plugin (`ModelContextProtocol`), experimental.
  [Epic's documentation](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-mcp-in-unreal-editor):
  HTTP at `http://127.0.0.1:8000/mcp`, no authentication, local use only, one tool call at a time,
  also needs "All Toolsets". `-ModelContextProtocolPort=N` changes the port.
- **Toolsets** under `Engine/Plugins/Experimental/Toolsets` include editor control (with
  `StartPIE`, `StopPIE`, `CaptureEditorImage`), automation tests, Blueprints, Niagara, PCG, state
  trees, MetaSounds and performance. So running, capturing and testing need no third-party server. Whether an agent can send
  player input during play was not checked, for either engine.
- **Skills:** the documentation mentions an `unreal-mcp` Claude Code plugin with a
  `create-toolset` skill. Where it is published was not found.
- **Third party, for engines before 5.8:**
  [chir24/unreal_mcp](https://github.com/chir24/unreal_mcp) (README says MIT, UE 5.0 to 5.9; not
  affiliated with Epic). Not planned; Epic's server is the default.
- **Licence:** Epic's EULA no longer forbids giving engine code to generative AI, according to
  secondary reports of an announcement Epic made in late 2026. Epic's pages refused the fetch, so
  **unverified: the owner reads the current EULA before agents work on engine code.** MetaHuman
  content is reported to have its own limits.

### What was wrong in Apollo's Unreal support (all four fixed 2026-12-27)

1. `providers/unreal.py` runs `-run=apollo_unreal_check`. No such commandlet is in this
   repository, so the import check cannot work. Its tests use a fake provider.
2. The provider does not find an installed engine: it reports "not installed" on this Mac unless
   `APOLLO_UNREAL` is set.
3. `tools/validate/unreal.py` imports `tools.unreal`, `tools.content` and `tools.asset`, which are
   not in this repository.
4. `studio/connected.py` looks for an Unreal MCP server on port 8737; Epic's uses 8000.

## Fab and Quixel

Asked by the owner (2026-12-26): search Fab and get assets from the user's account, Quixel included.
**Apollo never buys.** Only what the user already owns, or what is fully free.

### Rule: only through Epic's own interfaces

Apollo does not call fab.com, scrape it, or handle Epic passwords, tokens or cookies. No official
public Fab API was found. Fab's terms of 9 October 2024, as quoted by a
[third party](https://github.com/db-lyon/ue-mcp/issues/1485), forbid automated access outside
interfaces Epic provides or approves. Tools that reuse the launcher's login or browser cookies are
not used. The current terms were not read: **the owner reads them before this is built.**

### Route A: Epic's Fab tools in the Unreal editor

The Fab plugin in UE 5.9 (`Engine/Plugins/Fab`) has a `FabToolset` module for agents. Read in the
source, not run:

| Tool | Does |
|---|---|
| `SearchFabListings` | searches the marketplace; `bFreeOnly` for free listings |
| `SearchFabMyLibrary` | searches what the user owns |
| `GetFabListingDetails` | licences, prices, `aiTrainingForbidden`, `aiGenerated` |
| `InstallFabListing` | installs an owned or free listing into the open project |
| `SearchFabSellers`, `FabSignIn` | sellers; Epic sign-in in the user's browser |

It has no tool that buys, claims or accepts a licence. A licence not yet accepted, or a listing free
for a limited time, needs the user on fab.com. Apollo offers these tools and nothing else for Fab,
and adds no browser automation of fab.com. An agent with editor or shell tools could still drive
the editor's Fab tab, so purchase pages stay off limits in the agent's instructions too; that is an
instruction, not a lock.

To confirm: that the toolset loads when Toolset Registry is on, and works on macOS. It needs a
running editor, so it serves Unreal projects.

### Route B: Fab in the Epic Games Launcher, for Godot and the library

The [launcher exports assets](https://dev.epicgames.com/documentation/fab/exporting-assets-from-fab-in-launcher)
to a disk folder or to a local port as JSON (Windows and macOS). Apollo listens or watches the
folder and imports what arrives into the asset library, then processes it like any other source. The
user searches and picks in the launcher, so search inside Apollo stays Unreal-only. No Linux, no
official Godot plugin found. Not tried.

### Quixel

- Megascans come through Fab, so routes A and B cover them. Quixel Bridge is legacy; it is not
  integrated.
- Third parties report that the whole Megascans library has been free on Fab again since November
  2026 ([80.lv](https://80.lv/articles/entire-quixel-megascans-library-now-available-for-free/));
  no Epic announcement was read. Apollo decides "free" from what Fab says about each listing.
- Older Bridge or Quixel downloads keep the licence they came with, which may be Unreal-only.
  Such files are imported only for Unreal projects unless the user says the licence allows more.

### Search inside Apollo for every engine

The owner wants it if the licence allows. Possible way, using only Epic's interface: Apollo drives
`FabToolset` in a small helper Unreal project, then brings the files into the library. It needs
Unreal installed and running, and is built **only if Fab's terms allow** using those tools for a
game in another engine. Whether the original files (not `.uasset`) can be had this way is untested.
Until both are settled, route B serves Godot, three.js and Unity.

### What Apollo records and enforces

- Per asset: Fab listing, licence name, how it was obtained, free or owned, the AI-training flag.
- **Engine use:** the [Fab Standard License](https://www.fab.com/eula) is summarised as not limited
  to Unreal; the full text was not read. `uefn-reference-only` and Unreal-only licences are never
  published into a Godot project.
- **AI:** an asset flagged `aiTrainingForbidden`, or whose flag is unknown (likely for route B), is
  not given to any generative stage (retexture, image-to-3D, pictures of it as input). Whether an AI
  coding agent may read such files is not settled by Epic.
- **Web games:** a three.js build serves model files that anyone can download. Whether that counts
  as redistribution under the Fab licence is unread, so publishing a Fab asset to a web project warns.
- **Git:** Fab files may be shared with collaborators in a private repository, not redistributed.
  Publishing a Fab asset warns about this, and more strongly if the remote is public.

## Godot: tools

- Godot and Blender are installed here; Apollo's Godot import check has run for real.
- [godot-mcp](https://github.com/Coding-Solo/godot-mcp) (MIT, `npx @coding-solo/godot-mcp`, Node
  18+): not yet tried. Add to Models & tools > Downloads, asked before install.

## Phases

Each ends with something a person can use, and a line in `AGENT_HANDOFF.md` saying what was run.

### 0. Ground (done 2026-12-27)
- Kiln work is merged. Dungeon Heart's game files are committed (working tree clean); whether they
  were reviewed was not checked.
- `PRODUCT_VISION.md` and `AGENTS.md` describe the game studio.

### 1. Project knows its engine (built 2026-12-27)
- `apollo/project.json` records engine and version; detected from each engine's project file.
- Navigation by area. Overview with brief and tasks. No new behaviour.
- Done when: Godot, Unreal, three.js and Unity folders open and show the right engine.

### 2. Godot: build (built 2026-12-27)
- How: `studio/builds.py`. A task's branch lives in a Git worktree under Apollo's data folder; the
  task's chat runs its outside agent there; the Build page shows the diff and merges it as one
  commit. A task's agent gets the same Apollo tools as any chat.
- Left: godot-mcp in Models & tools (not tried), and the Done-when below on Dungeon Heart itself.
- Open an existing project (Dungeon Heart); a new one from a minimal template. godot-mcp installable.
- A task starts an agent on a branch; diff review and merge in Apollo.
- The chat's external agents already start in the project folder, ask the admin for permission and
  get Apollo's tools (above). Decide which of them a task's agent gets.
- Done when: an agent makes one small change to Dungeon Heart, and the person reviews and merges it.

### 3. Godot: play (built 2026-12-27)
- How: `studio/play.py` and the Play page. Pictures come from `godot_capture.gd`, passed to Godot
  from outside the project. Tests are `tests/run_tests.gd`, if the game has one. A branch runs only
  after a person agrees, and again after it changes.
- Left: an agent sending player input, and godot-mcp.
- Run, stop, logs, screenshot, tests. Pinned note on a screenshot becomes a task.
- Done when: a bug is found, noted, fixed and re-run inside Apollo.

### 4. Godot: a whole small game (under way, 2026-12-27)
- Export is built: the Play page exports with the game's own presets to
  `<data dir>/studio/exports/`. Dungeon Heart's macOS build, made on a throwaway clone, runs
  outside Apollo.
- A headless balance simulation (`tests/run_tests.gd`, idea 6) is on the game's branch.
- Ideas 1 to 5 have a first version on that branch: synergies and cards, trap upgrades, three hero
  kinds, three dungeons, synthesized music.
- Left: the person playtests (balance, feel, sound) and merges.
- Dungeon Heart: tasks from its idea queue, playtests, sound, export. New art stays hand-made.
- Done when: the exported build runs outside Apollo. Gaps found here are fixed before phase 5.

### 5. Unreal (built 2026-12-27)
- How: the import check is `tools/core/unreal_check.py`; engines are found where the Epic
  Launcher puts them; a C++ template; Play compiles, runs `-game`, runs `Project.` automation
  tests and packages for this machine. The dead `validate unreal` command is removed.
- Pictures and input come from Apollo's own plugin (`studio/unreal_capture/`), loaded from outside
  the game.
- Left: Epic's MCP plugin (editor control) is not wired in.
- Fix the four problems above; replace the import check with an editor Python script that lives in
  this repository and is run against a real project.
- Detect installed engines. Enable and start Epic's MCP plugin in the project only after asking.
  Start the editor with a free port and point the agent at it.
- Run, logs, screenshot, tests, package.
- Done when: the phase 4 loop works in an Unreal project.

The Unreal fixes (1 to 4 above) do not depend on phases 2 to 4 and can be pulled forward.

### 6. Fab and Quixel
- 6a, with phase 5: Epic's Fab tools for Unreal projects; record licence and flags on import.
- 6b, any time after phase 1: receive the launcher's exports into the library (any engine).
- Done when: an owned and a free asset reach a project with their licence recorded, and a paid,
  unowned one is refused.

### 7. three.js (built 2026-12-27)
- How: a template (`studio/web_template/`), `web_capture.mjs` with the game's own Vite and
  `playwright-core`, in the installed Chrome. The game runs in a browser window of its own, not
  inside Apollo's page. Tests are `npm test`, the export is `npm run build`.
- Left: only Vite games run; Playwright MCP is not wired in.
- Template, run, Playwright for logs, screenshots and input, build.
- Done when: the phase 4 loop works for a small web game. Small enough to move before Unreal if wanted.

### 8. Unity (written, never run)
- Detection, tests (`-runTests`) and build profiles (`-build`) are written from Unity's
  documentation and tested with a stand-in. Playing needs the Unity editor.
- Left: install Unity (ask first) and a licence, run it for real, unity-mcp, the import check.
- Install Unity (ask first). Adapter, unity-mcp, replace the unproven import check.
- Done when: the phase 4 loop works in a Unity project.

## Risks

- **Unreal's MCP is experimental** and its API may change. Keep the adapter thin and pin the
  engine version per project.
- **Reference machine has 16 GB.** An Unreal editor beside a model run will not fit; Apollo's
  heavy queue should count an open editor. Not measured.
- **No authentication** on Epic's local server: any local process can drive the editor.
- **Blender:** agents build with scripts Apollo runs in a background Blender (ADR 0011). No
  Blender MCP server is used.

## Decided by the owner (2026-12-26)

1. The agent rules in ADR 0009: yes.
2. First game: Dungeon Heart.
3. Unreal: C++, not Blueprints.
4. Export platforms come from the engine, not Apollo.
5. Fab search inside Apollo: if the licence allows it.

## Open

- Read Fab's current terms and the Unreal EULA (both refused the fetch).
- The small 3D test game for Unreal.
