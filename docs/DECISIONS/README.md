# Architectural decision records

One file per decision: `NNNN-short-title.md` with Status, Context, Decision, Consequences,
Alternatives. Superseded records stay, marked `Superseded by NNNN`.

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-keep-stack-extend-cli.md) | Keep Next.js + stdlib Python CLI; core lives in the backend | Accepted |
| [0002](0002-cross-platform-any-hardware.md) | Windows, Linux, macOS on any hardware; M1 16 GB is a reference, not the target | Accepted |
| [0003](0003-file-based-asset-library.md) | File-based asset library with JSON manifests, no database | Accepted |
| [0004](0004-licence-records-and-blocking.md) | Licences recorded per component; worst-of combination; EU/commercial blocking | Accepted |
| [0005](0005-first-vertical-slice-prop3d.md) | First vertical slice: `prop-3d` for Godot | Accepted |
| [0006](0006-providers-as-processes.md) | Heavy providers run as separate processes in their own environments; MCP only for agents | Accepted |
| [0007](0007-mcp-full-control-from-routes.md) | A full-control MCP token gets every REST route as a tool | Accepted |
| [0008](0008-project-folders-and-agent-scripts.md) | A project is a folder; agents may script Blender to make and change models | Accepted |
| [0009](0009-apollo-becomes-a-game-studio.md) | Apollo becomes a game studio; Godot, Unreal, three.js, Unity | Accepted |
| [0010](0010-agents-may-use-blender-mcp.md) | Agents make and change models through Blender MCP, without approval | Replaced by 0011 |
| [0011](0011-agents-build-with-scripts-run-by-apollo.md) | Agents build models with scripts Apollo runs in a background Blender | Accepted, changed by 0014 |
| [0012](0012-agent-pages-run-in-a-sandbox.md) | A page the agent writes may run in a sandbox; WebRTC is not stopped | Accepted |
| [0013](0013-split-into-projects-by-logic.md) | Split into template, engine, shared and app projects | Accepted |
| [0014](0014-blender-mcp-for-skills-that-need-it.md) | Blender MCP is offered only while a skill that needs it is on | Accepted |
| [0015](0015-pixel-engine-for-pixel-art.md) | pixel-engine, for pixel art drawn by scripts | Accepted |
