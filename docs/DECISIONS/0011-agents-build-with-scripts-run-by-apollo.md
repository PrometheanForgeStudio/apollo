# 0011: Agents build models with scripts that Apollo runs in a background Blender

Status: Accepted (owner, 2026-12-27). Replaces 0010. Changed by [0014](0014-blender-mcp-for-skills-that-need-it.md).

## Context

Under ADR 0010 agents drove the person's open Blender through Blender MCP. The code was not kept, so
nobody could read how a model was made or make it again, and Blender had to be open.

## Decision

- Agents make and change models with one tool, `run_build_script`. Apollo runs the script in a
  background Blender (`--factory-startup`). No Blender window and no add-on is needed.
- Each script is kept, numbered, in `<library>/<asset-id>/scripts/`, never in Apollo's repository or
  the game's. `work.blend` beside them holds the model between runs. A failed script changes nothing
  and is kept as `.failed.py`.
- No Approve card, as before. The script is not sandboxed (changed 2026-12-28: it is on macOS, see
  `SECURITY.md`). The tool is given to the chat, the agents
  Apollo runs and full-control tokens; not to read-only tokens, the assistant automation or the
  advisor (`metadata={"changes": True}`).
- Blender MCP is removed: its download, its component, `open_blender` and the viewport picture.
- A version still comes only from `import_project_model`.
- ADR 0008's approval still applies to the web app's own script buttons.

## Consequences

- A model's scripts show how it was built. Run in order, without the failed ones, from the same
  start, they build it again, unless one used something that has changed since (a download, a file).
- The person cannot watch or edit by hand while the agent works. The live preview shows the picture
  of the last run.
- Each run starts Blender again, and renders pictures unless told not to.
- Any admin who can chat can have code run on the computer Apollo runs on.

## Alternatives

- Save the script in Apollo and run it through Blender MCP: saving would rest on the agent following
  instructions.
- Run it in the open Blender through the add-on's socket: needs Blender open. Not chosen.

## Addition, 2026-12-29: the scripts as workflow steps

The owner asked for a model's build scripts to be editable nodes of its workflow. Run from there,
each is a `mesh.build` stage that waits for a person, as ADR 0008 has it for scripts run from the web
app, since it may have been edited. An agent's own `run_build_script` is unchanged.
