# 0014: Blender MCP comes back, for the skills that need it

Status: Accepted (owner, 2027-01-01). Changes 0011.

## Context

ADR 0011 removed Blender MCP. Skills written for it, such as the original blender-kiln, work in the
person's open Blender through its tools and cannot be used as they are without it.

## Decision

- `run_build_script` stays, and stays the default way to make and change models.
- A skill needs Blender MCP when its `SKILL.md` front matter `allowed-tools` names a
  `mcp__blender__` or `mcp__Blender__` tool. Only skills Apollo sees count (its own and the
  admin's), minus those switched off in AI settings (`prometheus/studio/blender_mcp.py`).
- While one does, and the server is installed, Apollo gives it to its own assistant and to the
  agents it runs (ACP). Calls to it are not asked about. Otherwise nobody is given it.
- The server is the official Blender Lab one (v1.0.3, pinned by commit, GPL-3.0-or-later),
  downloaded from the Downloads tab when the person asks and never shipped.
- `open_blender` is back, with an Approve card, and refuses while no skill needs the server.
- Results still come back as new versions (`import_project_model`).

## Consequences

- Code sent through the server runs unsandboxed and unapproved, and is not kept. Any switched-on
  skill can turn it on for every chat, so switching such a skill on is the consent.
- While on, the whole server is offered, not only the tools the skill names, and in every chat.
- It needs a running Blender with the add-on, so not a server without a screen.
- Agents started outside Apollo add the server to their own settings.

## Alternatives

- Always offered once installed (0010): more reach than most work needs.
- Fork the skills to use `run_build_script`: a fork to keep up to date for each one.
- MCP for Blender (ahujasid) as a second server: not done.
