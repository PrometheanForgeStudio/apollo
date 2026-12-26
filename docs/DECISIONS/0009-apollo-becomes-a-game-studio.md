# 0009: Apollo becomes a game studio; assets are one part of it

Status: Accepted (owner, 2026-12-26): the direction; Godot, Unreal, Unity and three.js, Godot
first; the rules under "What agents may change"; C++ for Unreal; Dungeon Heart as the first game.

## Context

Apollo is a game-asset studio (`PRODUCT_VISION.md`). The owner wants to build a whole game in it,
with any engine, Blender and other tools. Much of what that needs exists: folder projects (ADR
0008), external agents with permission requests, full control over MCP (ADR 0007), durable runs,
reviews, pinned notes, engine import checks and publishing into the game.

## Decision

- **Expand Apollo. No second app.** A game project is the unit; assets are one area inside it.
- **Four engines:** Godot, Unreal, three.js (web) and Unity, in that order.
- **Apollo is the harness,** not an engine: structured tools and agents around the chosen engine.
  What the engine decides stays with it, export platforms included.
- **Unreal gameplay code is C++.** Agents do not author Blueprints.
- **One adapter per engine**, extending `tools/core/engines.py`: detect, create or open a project,
  run it, capture logs and screenshots, run its tests, export a build, connect its MCP server.
  A feature an engine cannot do is shown as unavailable, not hidden or faked.
- **Use the engine's own tools.** Apollo does not rebuild an editor. Agents drive the engine
  through its command line and, where one exists, its MCP server (for Unreal, Epic's own).
- **Fab and Quixel** assets come only through Epic's own interfaces (the editor's Fab tools, the
  launcher's export). Apollo never buys or claims anything and holds no Epic credentials.
- **The loop is the product:** brief, task, agent change, run, capture, pinned note, fix.

### What agents may change

ADR 0008 lets an agent write Blender scripts for models, with approval. Game code is wider:

- An agent works on a Git branch of the game project, never on its main branch.
- The person reviews the diff in Apollo and merges. Apollo does not merge or push on its own.
- A project that is not a Git repository gets no agent code changes until it is one.
- What an agent asks permission for while it works stays with the admin, as in the chat today.
- "Run", "test" and "export" execute code the agent wrote, with the user's own rights. Apollo
  cannot sandbox an engine editor. The first run of a changed branch asks first and says this.

Asset processing stays deterministic (`AGENTS.md` rule 7). Downloads, paid services, licence
approvals and publishing keep their current rules.

## Consequences

- `PRODUCT_VISION.md` and `AGENTS.md` describe an asset studio and need updating (plan, phase 0).
- Navigation is reorganised around the project.
- An engine's own MCP server can change a project without Apollo seeing each call. Branch review
  is what catches it; binary files (`.uasset`, `.scn`) cannot be reviewed as a diff, only listed
  and tried.
- Code written by agents belongs in the AI-content disclosure.
- Much of the current asset work is unverified in real engines and on Windows and Linux. A wider
  scope makes that worse unless each phase ends on a real game.

## Alternatives

- A new app that calls Apollo for assets: two copies of projects, agents, runs and reviews.
- Embedding only the engines' MCP servers in an agent chat, with no run or review loop: little
  that Claude Code alone does not already do.
- Apollo's own editor or engine: out of reach and not wanted.

See `docs/GAME_STUDIO.md` for the plan.
