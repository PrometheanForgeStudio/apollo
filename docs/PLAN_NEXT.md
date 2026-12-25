# What to do next

Written 2026-12-25, for a new session. Status of what exists: `FEATURE_PARITY.md`, `PIPELINES.md`,
`AGENT_HANDOFF.md`.

## The goal (owner)

A studio for any game or project that needs 3D and 2D assets, music and other sound, like Meshy.
It does at least everything AssetFurnace does, natively, and more.

## Owner's rules

- Nothing tuned to one model, character or game.
- Every new dependency or model is installable from the app ("Models and dependencies"), with its
  size, source and licence shown and agreed before any download.
- 2D parts for animation are optional. Make the whole picture first, then draw each part whole from
  it. Never cut parts out of the picture.
- Models not licensed for the EU may only be an opt-in alternative (`AGENTS.md` rule 4).
- Work in a git worktree under `../worktrees/`; commit and push only when asked.

## Order

1. **Pull request** for `feat/feature-parity`.
2. **Music and sound effects** (next feature; below).
3. **Textures and materials** (`texture-pbr` in `PIPELINES.md` §3).
4. **2D, to finish:** parts for pixel art; rig, walk cycles and engine export for the parts.
5. **VFX** (`vfx-godot`).
6. **3D, still open:** Stable Fast 3D (conditional licence); retopology and baked normal maps for
   LODs; mesh compression (gltfpack); FBX, OBJ, STL and USDZ export; one text-to-character flow;
   MCP tools for the newer features.
7. **Prove what is built:** 2D packages in an engine; Roblox export in Roblox Studio; Unity bone
   names in Unity; hero face collar (ragged on the one character tried); Windows and Linux.

## Music and sound effects: what is known

Nothing was built. Read on 2026-12-25, not run:

- There is no `sfx` or `music` pipeline. `audio` and `music` asset categories exist, and so does
  `validate_audio` (true peak ≤ −1 dBTP; −24 LUFS ±2; `ASSET_QUALITY.md` §4).
- `providers/ace_step.py` runs an `ace-step` program. ACE-Step 1.5 does not declare one (its
  `pyproject.toml` has `acestep`, `acestep-api`, `acestep-download`, `acestep-openrouter`), so the
  provider needs rewriting: a worker script run by ACE-Step's own Python, using
  `acestep.inference.generate_music` (see its `run_generate_test.py`).
- This Mac has ACE-Step 1.5 in `~/ACE-Step-1.5` (commit `dce6214`, its own Python 3.12 venv) with
  the `acestep-v15-turbo` DiT, the 1.7B language model, the Qwen3 embedding and the VAE (9.4 GB).
  The smoke test asks for the 0.6B language model, which is not there. Research notes report
  5-10 minutes a track and out-of-memory risk on 16 GB.
- `providers/ffmpeg_audio.py` only measures. Trimming, loudness normalising, loop seams and OGG
  export are not written. ffmpeg is installed.
- SEGAN (`segan`, installed) already synthesises sound from a source file
  (`audio.compile.from-text`).

Proposed: fix the ACE-Step provider and add it to Models and dependencies; `music` and `sfx`
pipelines (generate, trim, normalise, loop check, OGG/WAV); a player in the studio.

**Owner to decide: which sound-effect model to download.** Licence facts are from
`RESEARCH/candidates-audio.md`; check them again first.

| Option | For | Against |
|---|---|---|
| Procedural (sfxr style) | no download, any machine | retro and interface sounds only |
| MOSS-SoundEffect v2.0 | Apache-2.0, has an MLX port | training data not disclosed |
| Stable Audio 3 Small SFX | best rated; clearer training data | gated; registration needed; free only under US$1M revenue |

## Loose ends

- The base checkout (`main`) has uncommitted copies of the `pnpm dev` change that is also on the
  branch (`README.md`, `docs/DEVELOPMENT.md`, `apps/server/package.json`). They block updating
  `main` after the merge; the owner has to agree before they are discarded.
- `Limbicnation/pixel-art-lora` (325 MB) is in the Hugging Face cache and unused.
