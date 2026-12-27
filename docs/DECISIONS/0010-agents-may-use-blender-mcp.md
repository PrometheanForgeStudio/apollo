# 0010: Agents may work in the person's open Blender through Blender MCP

Status: Replaced by [0011](0011-agents-build-with-scripts-run-by-apollo.md)

## Context

ADR 0008 lets an agent write a Blender script that a person approves before a background Blender
runs it. blender-kiln instead drives the Blender the person has open, through a Blender MCP server,
so the agent can look, adjust and look again, and the person can watch and edit.

## Decision

- Agents make and change models only through a Blender MCP server of their own program. Code sent
  that way runs at once: no approval, no saved script and no automatic version. The `create_model`
  and `change_model` tools are gone, and the run tools refuse `create-3d` and `change-3d`.
- When Blender is not serving, `open_blender` starts it with the add-on's server.
- The server is the Blender Foundation's (Blender Lab, v1.0.3, pinned by commit), not the community
  `mcp-for-blender`. Apollo downloads and installs it when asked (Models & tools), opens Blender with
  its add-on, and gives it to its own assistant and to the agents it runs (ACP), whose calls to it
  are not asked about. Agents started elsewhere add it to their own settings.
- Results come back as a new version (`import_project_model` with `asset_id`, from
  `<project>/apollo/incoming/`).
- ADR 0008's approval still applies to every script given to Apollo itself: the web app's own buttons.
- Any admin who can chat can have code run on the computer Apollo runs on.
- Making models needs a computer with a screen: a server in a container cannot.

## Consequences

- The safety of this path rests on the agent's program and its own permission settings. The code
  is not sandboxed and can touch anything the person's Blender can.
- Work is recorded only once it is imported.
- Server and add-on are GPL-3.0-or-later; Apollo downloads them and ships neither.

## Alternatives

- Send only approved scripts to the open Blender: keeps approval and versions. Offered, not chosen.
- Background Blender only: no looking round or editing by hand while it works.
