---
name: build-game
description: Build a mechanic, feature or fix in the game's code with Apollo - read the design and the task, change the code on the task's branch, write tests, run the game, look at it, play it and report what was checked. Use when working on a game task, fixing something seen in the running game, playtesting, balancing, or adding tests or an export preset.
---

# Build and check

## Before

1. `game_overview`: the engine, the tasks and what exists. `read_design` for the pages the task
   names, and always the mechanics it touches.
2. Follow the game's own rules (its README, CLAUDE.md or AGENTS.md): language, style, where numbers
   live, what art is allowed.
3. Code changes go on a task's branch: the person presses Build on the task, which gives you a
   working copy of your own. In any other chat, don't edit the game's code.

## Build

- The smallest change that does the task. Gameplay numbers where the game keeps them.
- Read where the mouse is from the input event, not from `get_mouse_position()`: it serves touch,
  and it is what `game_input` can reach.
- Scenes, levels and prefabs: `run_editor_script` makes and changes them with the engine's own API
  (Godot, Unreal, Unity) and prints what is in them. Unreal levels and Blueprint data are binary
  files, so this is the way to read them. Write scripts that can run twice without harm.
- Art drawn by code (shapes, gradients, shaders, particles) is part of the code: write it when the
  task or the design asks for it. Files of art or sound (models, images, music, effects) go through
  Apollo's assets, with their licence; don't download or make your own into the game unasked.

## By engine

| | Godot | three.js (Vite) | Unreal |
|---|---|---|---|
| Code | GDScript | JavaScript in `src/` | C++ in `Source/`, not Blueprints |
| Tests | `tests/run_tests.gd` | `npm test` | automation tests named `Project.…` |
| See and play it | yes | yes | yes; no `action` events, keys use Unreal names (`SpaceBar`, `W`) |
| Export | the game's presets | `web` (`npm run build`) | packaged for this machine |

Other engines are tested, simulated and exported by their own tools. Apollo can't show or play them,
and runs them without a sandbox. Say that nobody has seen the change running.

| Engine | Tests | Simulation | Export |
|---|---|---|---|
| Bevy | `cargo test` | `examples/simulate.rs` | release build |
| Ebitengine | `go test ./...` | `cmd/simulate/` | build |
| pygame | `tests/test*.py` (unittest) | `tests/simulate.py` | none |
| LÖVE | `tests/run_tests.lua`, loaded by `love . --test` | `tests/simulate.lua`, by `--simulate` | `.love` |
| Defold | none | none | bob bundle |
| Roblox (Rojo) | none | none | `.rbxl` place |

A web game needs `install_packages` once in each working copy. Unreal compiles before it runs, which
takes minutes; print what you need to check with `UE_LOG`.

## Check

- **Tests**: test rules and numbers without a window. A Godot test script is a SceneTree script
  that ends with `quit(0)` when all pass and `quit(1)` otherwise. Run them with
  `start_game(kind="tests", build=...)`.
- **Play it**: `start_game(build=...)`, `game_picture`, `game_input`, `game_log`, `stop_game`.
  Look after every step. Random layouts move things: read the picture, don't reuse positions.
  `fresh=True` plays as a new player.
- **Timing and motion**: the game runs on between your calls. End a `game_input` with
  `{"type": "speed", "scale": 0}` to pause it while you look (Godot, Unreal); `speed` above 1
  reaches a late screen sooner. `game_watch` shows movement over a few seconds.
- **Sound**: you can't hear it. In Godot the text beside a picture lists what played since the last
  one and the loudest level; check that each sound the design asks for shows up there.
- **Balance**: `tests/simulate.gd` (a SceneTree script; a web game's `simulate` npm script) plays
  `APOLLO_SIM_RUNS` games by the game's own rules, with a simple player, and prints win rate,
  length and what ended each. Run it with `simulate_game`. Change one number at a time and report
  before and after.
- **Export**: `export_game(preset)` uses the game's own presets. None yet: add
  `export_presets.cfg` as a task.
- **The build, last**: after an export, `start_game(kind="build", preset=...)` runs what people get.
  Play it with `game_picture` and `game_input`, then `stop_game` for the verdict. A project that
  runs can still export without a file it needs.

## Report

The design pages are the game's, not the branch's: on a task's branch, change a page only for what
the person decided, and put other changes it needs in your report.

Go through the task's `criteria` one by one: met, not met or not checked, and what showed it. Don't
reword them to fit what you built. Results name the code they ran (`code`); after a later change,
run the tests again.

Say what changed, what you ran and saw, and what you did not check. The person reviews the diff and
merges it. Never merge or push.

What you couldn't check, say plainly: a person's ears and hands are still the test for feel.
