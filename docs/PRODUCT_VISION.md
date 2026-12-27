# Product vision

Status: agreed direction, 2026-12-18; widened to a game studio 2026-12-26 (ADR 0009). Owner: project owner. Changes go through an ADR in `docs/DECISIONS/`.

## One sentence

Apollo is a local-first game studio: agents and structured tools around your game engine
(Godot, Unreal, three.js or Unity), taking a game from brief to exported build, and telling you
truthfully what ran where, under which licence, and what you have checked.

A game project is the unit. Assets are one area inside it: Apollo plans, runs, checks, versions and
packages them across the best available tools. The loop is brief, task, agent change, run, capture,
pinned note, fix. What is built and what is planned: `GAME_STUDIO.md`.

## Users

| User | What they need from Apollo |
|---|---|
| Solo / indie developer | Usable assets without a pipeline team; no surprise costs; clear licence status before shipping |
| Technical artist | Repeatable, scriptable pipelines; control over each stage; inspectable intermediates |
| Small studio | Shared conventions, provenance for legal review, engine-ready packages |
| AI coding agents | A CLI and HTTP surface they can drive, with checkpoints a human approves |

## Principles

1. **Integrate, don't recreate.** Apollo is not an engine or an editor. Blender, Godot, Unreal, ComfyUI, pixal3d.cpp, ACE-Step and others are
   providers. Apollo builds the orchestration, asset management, validation and UX around them.
2. **Truthful status.** An asset is *generated*, *processed*, *validated*, *engine-verified* or
   *exported*, and the UI says which. A mock never counts as a real run. Unknown licences stay unknown.
3. **Local first, any machine.** Windows, Linux and macOS; NVIDIA, AMD, Apple Silicon or CPU only.
   The registry says what runs on *this* machine, what would run elsewhere, and what needs a remote
   service. Remote providers are explicit opt-in per run, with cost and data flow shown first.
4. **Licences are first-class data.** Code, weights and output terms are recorded separately. The
   project's market is commercial and in the EU: a model whose licence does not cover that carries a
   warning and stays off until the person using Apollo approves it (owner, 2026-12-26).
5. **Versions, never overwrites.** A revision is a new version with its parent recorded.
6. **Deterministic where possible.** Agents may plan and configure; the asset processing itself
   runs through explicit, testable stages.
7. **Complete workflows over feature count.** One category done end to end before the next.

## How Apollo differs from Meshy-style generators

Meshy is a strong cloud product for text/image-to-3D with texturing, rigging and animation. Apollo
does not try to out-generate it with a single model. Its value is in the parts that get better
when tools are combined:

- One workspace across 3D, 2D, audio, VFX, with a shared asset model.
- Replaceable backends: swapping the 3D generator does not touch the library or other pipelines.
- Hardware- and licence-aware planning before anything runs.
- Provenance for every artifact (inputs, provider, model, version, seed, checksums, licences).
- Post-processing and validation as standard stages, with hard failures separated from warnings.
- Engine packaging with automated import checks (Godot's has run for real; Unreal's and Unity's have not).
- Offline by default; cloud services (Meshy included) are optional adapters.

## Completion levels (shared vocabulary)

| Level | Meaning |
|---|---|
| `draft` | Asset exists; nothing produced yet |
| `generated` | A provider produced a source artifact |
| `processed` | Post-processing stages ran (cleanup, scale, UVs, budget...) |
| `validated` | The asset passed every *error*-severity check of its validation profile |
| `engine-verified` | The target engine imported it and the import check passed |
| `exported` | A package with manifest, licences and report was written |
| `failed` | The latest run stopped on an error (the previous good version is untouched) |

For characters the level carries what exists: a static mesh that looks like a character is not
"rigged"; a rigged one is not "animated" (see `docs/ASSET_QUALITY.md`).

## Non-goals (for now)

- Training or fine-tuning foundation models.
- Recreating ComfyUI's graph editor or a DCC application.
- Multi-user hosting. Apollo is a single-user local app (remote access over a private network only).
- Promising parity with every specialist commercial tool in every category.
