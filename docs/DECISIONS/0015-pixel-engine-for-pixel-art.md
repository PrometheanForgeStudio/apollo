# 0015: pixel-engine, for pixel art drawn by scripts

Status: Accepted (owner, 2027-01-02).

## Context

Pixel art needs exact pixels, which image models often miss. pixel-engine
(2080online/pixel-engine, GPL-2.0-only) is one program that runs an agent's JavaScript and draws,
from the command line or as an MCP server. It is not a skill and has no MCP file, so the catalog
cannot install it.

## Decision

- muse downloads its release binary from the Downloads tab, pinned by version and checksum, and
  runs it as a separate program. It is never shipped with Apollo.
- While it is installed, Apollo gives its MCP server to its own assistant and to the agents it
  runs (ACP), without an Approve card. Installing it is the consent.
- The server reads and writes only the project's `apollo/incoming/`. Without an open project
  folder it is not offered.
- A workflow node, `image.pixel_script`, runs a script in its own stage folder. The script may
  come down a wire from an agent: pixel-engine confines it on every operating system.

## Consequences

- An agent cannot edit a game's sprite in place. The picture is drawn in `apollo/incoming/` and
  brought in by a pipeline or by the agent's own file tools.
- The confinement is pixel-engine's own folder check, not a sandbox of Apollo's.
- No release build for Intel Macs.
- Updates are a new pin in muse.

## Alternatives

- A catalog entry for a fork with a `SKILL.md`: the program would still need installing.
- The whole project folder: a script could then overwrite any file in it, Git's own included.
