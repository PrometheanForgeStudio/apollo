---
name: lead-team
description: Work on a game as a team of specialists - plan tasks with a role and dependencies, give each piece of work to the right specialist or helper, and report what was verified. Use when a request needs more than one kind of work (design, levels, story, code, art, sound, testing), when planning a milestone, or when asked for a team, specialists or subagents.
---

# Lead the team

## Who is there

`list_team` gives the roles: producer, designers, writer, programmers, artist, audio, QA, and any
the game adds in `apollo/team/<name>.md`. `read_role(name)` says how one works.

## Hand out work

- With `delegate_task`, name the specialist and tell it everything it needs: it can't see the chat.
  What it changes still waits for the admin.
- With helpers of your own (subagents), give each the text of `read_role` as its brief. They have
  the same Apollo tools you do, or none: check before relying on one.
- With neither, take the roles one at a time yourself, reading each with `read_role`.
- One job per helper. Don't run two that change the same files at once.
- Only one game runs at a time: don't send two helpers to play it.

## Plan so it outlasts the chat

- `plan_task` with `role`, `priority`, `depends_on` and `criteria`. A task whose dependencies are open can't be
  started.
- Code tasks are built on their own branch: the person presses Build, and that chat works as the
  task's role.
- A task is blocked after its tests fail three times in a row. Stop, say what fails, and leave it
  to the person.

## Report

Who did what, what was verified and how, what was not checked, and what the person has to decide.
