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
- New art and sound go through Apollo's assets, with their licence. Don't draw or download your own
  into the game unasked.

## By engine

| | Godot | three.js (Vite) | Unreal |
|---|---|---|---|
| Code | GDScript | JavaScript in `src/` | C++ in `Source/`, not Blueprints |
| Tests | `tests/run_tests.gd` | `npm test` | automation tests named `Project.…` |
| See and play it | yes | yes | yes; no `action` events, keys use Unreal names (`SpaceBar`, `W`) |
| Export | the game's presets | `web` (`npm run build`) | packaged for this machine |

A web game needs `install_packages` once in each working copy. Unreal compiles before it runs, which
takes minutes; print what you need to check with `UE_LOG`.

## Check

- **Tests**: test rules and numbers without a window. A Godot test script is a SceneTree script
  that ends with `quit(0)` when all pass and `quit(1)` otherwise. Run them with
  `start_game(kind="tests", build=...)`.
- **Play it**: `start_game(build=...)`, `game_picture`, `game_input`, `game_log`, `stop_game`.
  Look after every step. Random layouts move things: read the picture, don't reuse positions.
- **Balance**: a headless script that plays many runs and prints win rate, length and what killed
  the player, kept in `tests/` or `tools/`. Change one number at a time and report before and after.
- **Export**: `export_game(preset)` uses the game's own presets. None yet: add
  `export_presets.cfg` as a task.

## Report

Say what changed, what you ran and saw, and what you did not check. The person reviews the diff and
merges it. Never merge or push.
