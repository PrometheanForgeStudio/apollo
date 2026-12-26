# 0008: A project is a folder; agents may script Blender to make and change models

Status: Accepted (owner, 2026-12-26)

## Context

A project was a name for a game repository and a library folder, with one active project for the
whole server. The owner wants it to work as in VS Code: open a folder, keep many assets in it, and
create and change each from its own workspace, as in Kiln Studio (`docs/KILN_PARITY.md`). Kiln
makes and changes models by letting an agent write and run Python in Blender, which `AGENTS.md`
rule 7 did not allow.

## Decision

- A project is a folder. What Apollo keeps about it is in `<folder>/apollo/`: `project.json`,
  `.gdignore`, `assets/` (the library of ADR 0003, unchanged) and `uploads/`.
- A person publishes a packaged version into `<folder>/<type>/<name>/` in the game (`assets/` by default,
  `Assets/Apollo/` for Unity, `ApolloImports/` for Unreal, or a chosen one). `apollo/published.json`
  records what was written, so publishing replaces only Apollo's own unchanged files. Nothing is
  published by a run on its own.
- Each browser tab has its own project. Agents and the assistant use the one opened last.
- For making and changing models only, an agent may write a Blender script. The stage saves the
  script, asks for approval before running it and writes a new asset version. Every later step
  stays a tested stage. Built as the `change-3d` pipeline: only a person in the web app (or at the
  server's own command line) approves the script. The script is not sandboxed.

## Consequences

- Agents outside the web app may queue scripts: MCP tools marked `proposes` are offered to the
  chat's own agents and to full-control tokens. Approval still needs a person.
- Exports stay with their asset (`assets/<id>/exports/`), as before.
- Assets in a game repository are large binary files for its Git history to carry.
- Entries saved before this keep working, and their libraries can be copied into a folder.

## Alternatives

- `assets/` at the top of the folder: clashes with a game's own `assets/`.
- A database of projects with files elsewhere: the folder could not be moved or shared whole.
