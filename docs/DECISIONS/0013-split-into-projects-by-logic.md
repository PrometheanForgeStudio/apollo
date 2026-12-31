# 0013 Split into projects by what the code is for

Status: Accepted, 2026-12-31

## Context
A second app, for making videos and movies, is planned. Much of Apollo is not about games, and part
of it is not about creative work at all. The template already holds what any app needs.

## Decision
Five projects, dependencies pointing one way: `prometheus-shadcn` (any app) <- `hephaestus` (AI
workflow engine) <- `muse` (shared by the creative apps) <- `apollo` (games) and `dionysus` (video).
The names are proposals. Packages stay in workspaces inside their project. Plan:
`docs/PLAN_RESTRUCTURE.md`.

Boundaries are made inside Apollo first and code moves out last. Library files, workflow files and
node ids, CLI commands, REST routes, environment variables and data folders do not change.

Sharing across repositories, tried on 2026-12-31 with local repositories (pnpm 12.18.0, uv 0.13.13):
- uv installs a package from a tagged subdirectory and resolves its workspace sibling.
- pnpm cannot resolve a `workspace:*` dependency of a package installed that way. A peer dependency
  met by the app's own workspace copy installs and loads in Node. A Next.js build of such a package
  is not tried.

## Consequences
- A JavaScript package of `hephaestus` or `muse` names template packages as peer dependencies.
- `tools/tests/test_project_boundaries.py` holds which project a module belongs to and lists the
  imports that still point up; the list only gets shorter.
- `tools/tests/test_contracts.py` holds the node types and commands; CI already holds the API.

## Alternatives
- One repository per package (20): every change to a shared interface becomes several releases.
- One monorepo for everything: the video app and the template could not take only what they use.
