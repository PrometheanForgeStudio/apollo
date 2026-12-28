# What to do next

Written 2026-12-25, for a new session. This is the asset work; the game studio's order is in
`ROADMAP.md`. Status of what exists: `FEATURE_PARITY.md`, `PIPELINES.md`,
`AGENT_HANDOFF.md`.

Added 2026-12-26: Apollo is to become a game studio: Godot first, then Unreal, three.js and Unity. See
`GAME_STUDIO.md` and ADR 0009; the order below is the asset work.

## The goal (owner)

A studio for any game or project that needs 3D and 2D assets, music and other sound, like Meshy.
It does at least everything AssetFurnace does, natively, and more.

## Owner's rules

- Nothing tuned to one model, character or game.
- Every new dependency or model is installable from the app ("Models & tools > Downloads"), with its
  size, source and licence shown and agreed before any download.
- 2D parts for animation are optional. Make the whole picture first, then draw each part whole from
  it. Never cut parts out of the picture.
- A model whose licence limits use (EU, commercial) shows a warning and runs only once the Apollo
  user approves it (`AGENTS.md` rule 4).
- Work in a git worktree under `../worktrees/`; commit and push only when asked.

## Order

1. ~~Pull request for `feat/feature-parity`~~ (merged, apollo#6).
2. **Music and sound effects:** built on `feat/audio` (below); MOSS is slow here (`PIPELINES.md` §2n).
3. ~~Textures and materials~~ (built: `texture-pbr`, `PIPELINES.md` §2q; only made-up pictures tried).
4. **2D, to finish:** parts for pixel art; rig, walk cycles and engine export for the parts.
5. **VFX** (`vfx-godot`).
6. **3D, still open:** FBX, OBJ, STL and USDZ export; one text-to-character flow; MCP tools for the
   newer features. (AssetFurnace parity is finished: `FEATURE_PARITY.md`.)
7. **Prove what is built:** 2D packages in an engine; Roblox export in Roblox Studio; Unity bone
   names in Unity; hero face collar (ragged on the one character tried); Windows and Linux.

## Music and sound effects

Built: see `PIPELINES.md` §2n and `AGENT_HANDOFF.md` for what was and was not run.

Sound-effect model: the owner chose MOSS-SoundEffect; installed and run once. Open: it is slow.

## Loose ends

- `Limbicnation/pixel-art-lora` (325 MB) is in the Hugging Face cache and unused.
