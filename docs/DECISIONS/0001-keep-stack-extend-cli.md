# 0001 Keep the stack and extend the CLI

Status: Accepted, 2026-12-18

## Context
Apollo is a Next.js 16 app driving a stdlib Python CLI (`python -m tools`). The UI draws forms from
the CLI's argparse schema and never accepts command lines from the browser. The product vision needs
an asset library, provider registry, pipeline engine and validation.

## Decision
Keep both layers. Implement the core in `backend/tools/core/` (Python, stdlib only) and expose it as
CLI domains (`asset`, `provider`, `hardware`). The UI calls them as jobs (long work) or quick reads.

## Consequences
- One implementation serves UI, agents, scripts and CI.
- New commands appear in "All tools" with no UI work; dedicated pages are added where needed.
- Python must be available on the user's machine (it already is a requirement).

## Alternatives
- Rewrite the core in TypeScript inside Next.js: loses CLI/agent access, duplicates the backend.
- Add a separate Python web service (FastAPI): a second server, a dependency install, more attack surface.
