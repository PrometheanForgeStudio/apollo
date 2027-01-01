---
name: design-game
description: Design a game with the person in Apollo - write or update its brief and game design document (core loop, mechanics, content, levels, controls, art, audio, story, technical, milestones) and turn the design into small, checkable tasks. Use when the person has a game idea, wants the GDD written or changed, asks what to build next, or the design and the game no longer agree.
---

# Design a game

The design lives in the project: the brief (`brief`) and one Markdown page per subject. Every agent
reads it before building, so write what is true and decided, not what sounds good.

## Start from what exists

1. `game_overview`, then `read_design`.
2. A game that already has code: read its own notes (README, CLAUDE.md, AGENTS.md) and the code
   before writing about it. Describe what it does; mark what is only planned as **Planned**.

## Ask, don't invent

The game is the person's. Ask about what only they can decide: the fantasy, the player, the
platforms, the length, what it must not be, the art and audio they can actually make. Ask a few
questions at a time and offer a default with each. If they want you to decide, decide and write
**Assumed** beside it.

## Write

- `write_design(page, text)`, one page at a time. It replaces the page: read it first.
  `edit_design(page, old, new)` changes one passage.
- Order: brief, core-loop, mechanics, then what the game needs of content, levels,
  controls-and-ui, art, audio, story, technical, milestones. Skip pages a game doesn't need.
- A mechanic is: what triggers it, what changes, its numbers, how it combines with others, and how
  a playtest would show that it works.
- Keep each page short enough to be read before every task. Numbers that change during balancing
  belong in the game's balance file; the page says what they are for.
- `art` and `audio` end with a list of what the game needs, so that each item can become an asset.

## Plan

- The first milestone is the smallest thing that is playable from start to end.
- `plan_task(title, priority, depends_on, detail, criteria)` for each piece. `priority` is low,
  medium or high. `depends_on` holds the ids of the tasks that have to be done first, so add those
  first; empty when it can start now. What has to be true for it to work goes in
  `criteria`, one checkable statement each: one task is one change a person can review. The detail
  names the design page, says what to build and how to tell that it works.
- Don't add a task that is already on the list; `update_task` rewords or removes one. Don't mark
  tasks done: merging does that.
- Art and sound files are assets, not code tasks: make them with the apollo-assets skill and the
  pipelines. Art drawn by code (shapes, shaders, particles) is a code task.
- `apollo/` (brief, design, tasks) belongs to the game: the person commits it with the game.

## Keep it true

When a task changes how the game works, change the page too and say so.
