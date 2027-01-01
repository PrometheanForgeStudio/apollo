# Game studio plan

Written 2026-12-26, checked against the code 2026-12-27. Decision:
`DECISIONS/0009-apollo-becomes-a-game-studio.md`. Phases 0 to 3, 5, 7 and 8 are built; phase 4 waits
for a playtest; phase 6 is built for free listings, with no download tried.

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
| Agents model with `run_build_script` in a background Blender, without a card; Blender MCP only for skills that need it (ADR 0014) | Keep `run_build_script` the default; no viewport picture |
| Chat page, side panel, chats on an asset, questions from agents, live preview, change events (`muse_studio/changes.py`) | Phases 2 and 3 show agent work and run results with these, not new views or polling |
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

Extend `packages/apollo/src/apollo_games/engines.py`, which today only describes import checks.

| Operation | Godot | Unreal (5.8 and later) |
|---|---|---|
| Detect | `godot --version` | engine folders (e.g. `UE_5.9`), `Engine/Build/Build.version` |
| Create project | files written from a template | copy of a template, `.uproject` |
| Run | `godot --path <dir>` | `UnrealEditor <uproject> -game`, or `StartPIE` over MCP |
| Logs | process output | process output, `Saved/Logs` |
| Screenshot | a capture script in the running game | `CaptureEditorImage` over MCP |
| Tests | headless script runner | automation tests (`AutomationTestToolset`, or `-ExecCmds`) |
| Export | `--headless --export-release` (needs export templates) | `RunUAT BuildCookRun` |
| Agent tools | Apollo's `run_editor_script` | the same, or Epic's Unreal MCP as an integration |

Commands and flags above are to be confirmed by running them; none has been run for this plan.

## What an agent can do with a game

One set of tools for every engine (`studio/game_tools/`), so an agent knows the game and can
try it: `game_overview` and `read_design` to read it all; `write_design`, `plan_task` and
`edit_design` and `update_task` to design and plan; `start_game`, `simulate_game`,
`run_editor_script`, `export_game`, `install_packages` to run it (an Approve card each time);
`game_picture`, `game_watch`, `game_input`, `game_log`, `stop_game` to play it. The `design-game`
and `build-game` skills say how.

- **Unattended:** a person can switch one project to run, simulate, script and export without the
  card (Play page). Installing packages always asks. The switch is kept in Apollo's data.
- **Saves:** runs from Apollo keep their own save files (Godot, Unreal, Unity).
- **Time:** `game_input` can pause or speed up the game (not web games). Godot takes a seed.
- **Sound:** no agent hears it. Beside a picture, Godot and Unity list what played and how loud.
- **Editor:** `run_editor_script` (GDScript, Unreal Python, Unity C#) works on a task's branch
  only, so the diff is reviewed. godot-mcp was looked at and not added: it drives Godot's command
  line as these scripts do, and its `run_project` would skip the Approve card.

## Playing the build

The last check is the build people get, not the project: **Play build** on the Play page, or
`start_game(kind="build", preset=...)`, runs the last finished export of a preset. Pictures and
input work as on the game. Stopping it gives the verdict: passed if it drew a picture, printed no
error and didn't end with an error of its own. The result is kept with the code the export holds.

- **Godot:** a macOS (`.app`, `.zip`), Windows or Linux build, on that system. The program runs
  from a throwaway copy with an `override.cfg` that loads Apollo's capture script and flushes the
  log; the export is not changed. A release template ignores `--script`, hence the autoload.
- **Web:** `vite preview` of the export, with the game's own Vite and Playwright.
- **Not covered:** Godot's Web export, Unreal packages, Unity (its "Run" already plays a build).
- Stopped before the first picture (about 3 s after the game starts, later on a first launch),
  there is no verdict.
- A picture that is all black passes: look at it.

Limit: Godot gives no way to tell a game where an injected mouse is, so a game that calls
`get_mouse_position()` sees the real cursor. Reading the event's position works.

## Acceptance criteria that run

A task's criteria are lines of text. Each has a key made from its words (`overview.check_key`),
shown on the branch review and in `game_overview`. A test on the branch reports on one by printing
`APOLLO-CHECK <key> ok` or `APOLLO-CHECK <key> fail` in the normal test run. A printed `fail`
fails the run even if the test program ends well, and counts toward the block on a branch that
keeps failing.

- **Passed:** an `ok`, no `fail`, from a test run that ended well, on the code that is there now.
- **Failed:** any `fail` for the key in the last run of that code.
- **Not checked:** everything else: no test names it, the code or the wording changed since, or the
  run failed for another reason.

The states don't block a merge; the dialog says how many have not passed. A state is only as good
as the test behind it, which the agent may have written: a person reads it in the diff. On the
overview card criteria are still shown without states.

## The board

The task list as columns. Only `todo`, `doing` and `done` are stored; an agent's work places the
rest:

| Column | A task is there when |
|---|---|
| Backlog | `todo` |
| In progress | `doing`, and no agent was asked |
| Agent running | a reply is being written, or waits for the person |
| Review | the agent replied, or its reply failed |
| Done | `done`: merged, or moved there by a person |

Progress is shown only as the agent's own plan steps: there is no percentage otherwise. A task with
a branch is finished by merging it on the Build page, never from the board. After a server restart
a reply that was being written shows as ready for review.

## The team

`muse_studio/team.py`; one Markdown file per role in `studio/roles/`, or `<game>/apollo/team/<name>.md`:

```markdown
---
title: Combat designer
description: "Weapons, enemies and how a fight feels."
tools: [design, balance]
---
How this specialist works.
```

Tool groups are `design`, `plan`, `code`, `play`, `balance`, `export` and `assets`; every role can
also read the game. A role narrows the tools, it never skips an Approve card.

| Where | How a role is used |
|---|---|
| Chat with a model, Team on (Settings, AI; the default) | The assistant leads and delegates with `delegate_task`; specialists run one level deep, without the chat's history |
| A task's chat | The agent works as the task's role |
| Outside agents (Claude Code, omp) | `list_team`, `read_role` and the `lead-team` skill; they use their own subagents |

- Work is handed over through the design pages and the task list, not through shared chat.
- A plain model cannot edit files, so its programmers only reach the game through
  `run_editor_script`.
- A specialist waiting for approval is forgotten when the server restarts.
- Not built: specialists working at the same time, a model per role.

## Tasks that start themselves

`muse_studio/autopilot.py`; a switch on the task list, per game, off by default. State is in
`<data dir>/studio/autopilot.json`.

- The first `todo` task whose dependencies are done and merged gets its branch and a chat with the
  default model, in the name of whoever turned the switch on.
- When that reply ends, the Reviewer role reads the diff and the criteria in a new chat. It ends
  with `VERDICT: approve` or `VERDICT: changes`; changes go back to the builder's chat, twice at
  most. A failed criterion sends it back whatever the verdict says.
- A task stops, with the reason on its card, when nothing changed, its tests keep failing, a reply
  failed or was stopped or cut off by a restart, there was no verdict, or the reviewer changed
  files of the branch.
- One task at a time; none starts while three wait to be merged or discarded.
- Nothing is merged, and approvals are asked for as in any chat. An agent nobody answers holds the
  queue until its reply times out (30 minutes).
- A stopped task with a branch stays as it is: discard the branch and turn the switch off and on to
  have it tried again, or carry on in its chat yourself.
- Tasks built by hand are not reviewed this way.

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
- **Unity** (6000.7.1f1) runs tests, builds and plays from Apollo, checked on a small project
  (2026-12-28). A game runs as a player built from Apollo's copy of the project, which holds the
  capture script and saves under the company name `ApolloRuns`. Sent input needs the Input System
  package. `-quit` must not be used with `-runTests`. Batch mode needs the person's licence.
- Unity's import check for assets has not been run.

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
3. `packages/apollo/src/apollo_games/validate/unreal.py` imports `tools.unreal`, `tools.content` and `tools.asset`, which are
   not in this repository.
4. `studio/connected.py` looks for an Unreal MCP server on port 8737; Epic's uses 8000.

## Fab and Quixel

Asked by the owner (2026-12-26): search Fab and get assets, Quixel included. **Apollo never
buys.** The owner asked Claude to read the terms and decide (2026-12-27).

Read: the Fab EULA (1 October 2024) in full, the relevant parts of the Fab terms of service (9
October 2024), and [fab.com/llms.txt](https://www.fab.com/llms.txt), which documents a public
**Fab Agent API**. **Not read:** the Unreal Engine EULA (the fetch was refused), the Epic Content
License and the Fab plugin's documentation. This is not legal advice.

Decided: allowed for personal use, within these limits. A hosted or shared Apollo needs Epic's
written answer first.

1. Only the Fab Agent API or Epic's own Fab toolset. No scraping, private endpoints or tokens.
2. Each person accepts the Fab EULA themselves. Apollo and agents never do it for them.
3. Search when a person or agent asks; no copying of the catalogue.
4. Files stay in the person's library. Apollo ships none, and a public repository must not hold
   them.
5. The licence and source of each asset are recorded.
6. A listing its seller closed to AI (`isAiForbidden`), or whose flag is missing, is never brought
   in.

Built (`packages/muse/src/muse/market.py`, source `fab`): search and download of **free glTF** listings, not
mature ones. The download waits for a person, who sees that listing's licence and the Fab EULA;
approving it accepts them. There is no one-off acceptance for all of Fab. Search and details were checked against the live service. **No file
has been downloaded**, because that states a licence was accepted.

Not built: owned paid assets (needs an Epic token; the API doesn't say how to get one), FBX and
Unreal-only listings, the editor's `FabToolset` (usable through the Unreal MCP integration), and
receiving the launcher's exports.

## Godot: tools

Godot 4.7.2: runs checked on macOS and, in a container with a virtual screen, on Linux
(2026-12-28). Windows has not been tried.

## Unreal's MCP server

Checked 2026-12-28 on UE 5.9: the editor started with
`-EnablePlugins=ModelContextProtocol,AllToolsets` and `ModelContextProtocol.StartServer` serves
four tools that reach the engine's toolsets. To use it: enable "Unreal MCP" and "All Toolsets" in
the editor, start the server, then add an integration in Settings → AI with transport HTTP and URL
`http://127.0.0.1:8000/mcp`. Its calls ask for approval like any integration's. The plugin itself
warns that data sent through it to an AI service is Licensed Technology under the Unreal EULA and
that the user is responsible; that EULA has not been read.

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
- Left: the Done-when below on Dungeon Heart itself. It was met on a new small game, Ember,
  with Claude Code through Apollo's chat: designed, three tasks built, tested, played and merged.
- Open an existing project (Dungeon Heart); a new one from a minimal template. godot-mcp installable.
- A task starts an agent on a branch; diff review and merge in Apollo.
- The chat's external agents already start in the project folder, ask the admin for permission and
  get Apollo's tools (above). Decide which of them a task's agent gets.
- Done when: an agent makes one small change to Dungeon Heart, and the person reviews and merges it.

### 3. Godot: play (built 2026-12-27)
- How: `studio/play/` and the Play page. Pictures come from `godot_capture.gd`, passed to Godot
  from outside the project. Tests are `tests/run_tests.gd`, if the game has one. A branch runs only
  after a person agrees, and again after it changes.
- Since then: agents send input and see the result.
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
- How: the import check is `packages/apollo/src/apollo_games/unreal_check.py`; engines are found where the Epic
  Launcher puts them; a C++ template; Play compiles, runs `-game`, runs `Project.` automation
  tests and packages for this machine. The dead `validate unreal` command is removed.
- Pictures and input come from Apollo's own plugin (`studio/unreal_capture/`), loaded from outside
  the game.
- Since then: editor scripts, and Epic's MCP server works as an integration (above).
- Fix the four problems above; replace the import check with an editor Python script that lives in
  this repository and is run against a real project.
- Detect installed engines. Enable and start Epic's MCP plugin in the project only after asking.
  Start the editor with a free port and point the agent at it.
- Run, logs, screenshot, tests, package.
- Done when: the phase 4 loop works in an Unreal project.

The Unreal fixes (1 to 4 above) do not depend on phases 2 to 4 and can be pulled forward.

### 6. Fab and Quixel (free listings built 2026-12-28, see above)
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

### 8. Unity (built and run 2026-12-28)
- Detection, tests, builds (a build profile, or else this machine's), playing with pictures and
  input, and editor scripts.
- Left: the import check, and a real game rather than a probe.
- Done when: the phase 4 loop works in a Unity project.

## Risks

- **Unreal's MCP is experimental** and its API may change. Keep the adapter thin and pin the
  engine version per project.
- **Reference machine has 16 GB.** An Unreal editor beside a model run will not fit; Apollo's
  heavy queue should count an open editor. Not measured.
- **No authentication** on Epic's local server: any local process can drive the editor.
- **Blender:** agents build with scripts Apollo runs in a background Blender (ADR 0011). The
  Blender MCP server is offered only while a skill that needs it is on (ADR 0014).

## Decided by the owner (2026-12-26)

1. The agent rules in ADR 0009: yes.
2. First game: Dungeon Heart.
3. Unreal: C++, not Blueprints.
4. Export platforms come from the engine, not Apollo.
5. Fab search inside Apollo: if the licence allows it.

## Open

- Read the Unreal EULA (the fetch was refused).
- The small 3D test game for Unreal.
