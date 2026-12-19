# Roadmap

Updated 2026-12-18 (session 3). Each task lists dependencies and acceptance criteria. Task contracts for the
next tasks are in §6.

**Progress (session 3):** B1–B7 and C1–C5 are built and verified on the reference machine (macOS arm64);
see `docs/AGENT_HANDOFF.md` for evidence. Open: C3's negative case (a broken GLB failing the Godot check)
has a unit test on the verdict (exit code ignored) but no real broken-file run; C6 (Pixal3D through the pipeline) not run;
C7 done by removing the old create forms. B6 is unverified on Windows.

## Milestone A — Foundation and decisions

| Task | Status |
|---|---|
| A1 Repository audit (`docs/REPOSITORY_AUDIT.md`) | done |
| A2 Research: 3D, 2D, audio, characters/VFX/worlds (`docs/RESEARCH/`) | done (open gaps listed per file) |
| A3 Architecture, contract, pipelines, quality, security, testing docs | done |
| A4 ADRs 0001–0006 | done |
| A5 Agent instructions (`AGENTS.md`), handoff, changelog | done |

**Exit:** met when the research index and scorecards are merged (A2).

## Milestone B — Core workflow infrastructure

| Task | Depends | Acceptance |
|---|---|---|
| B1 Hardware probe + `tools hardware` CLI | A | JSON output on macOS verified; unit tests for parsers of `nvidia-smi`, `/proc/meminfo` text |
| B2 Licensing model | A | unit tests: worst-of combination, unknown default, `commercial-clear` needs evidence |
| B3 Provider contract + registry + `tools provider list/check` | B1, B2 | contract tests pass for every built-in provider; assessment levels unit-tested |
| B4 Asset library (`asset new/list/show`), atomic JSON writes, version folders | A | unit tests; manifests validate against schema ids |
| B5 Pipeline engine: DAG validation, persistent stage state, cancel, resume, retry rules, timeouts | B3, B4 | mock-provider tests for each behaviour |
| B6 Cross-platform job launcher (Python wrapper replaces `/bin/sh`; Windows cancel with `taskkill /T`) | — | vitest for argv; manual run on macOS; Windows verified when a machine is available |
| B7 Fix `source-assets` split (Node reads backend config; `~` expansion; env override) | — | Library page lists `~/apollo/source-assets` |

**Exit:** one provider executes a job, produces an artifact, registers provenance and reports a truthful result.

## Milestone C — First complete workflow: `prop-3d` for Godot

Chosen because every tool it needs is installed and verified on the reference machine (Blender 5.3,
Godot 4.7.2, AssetFurnace Pixal3D run recorded), it works on all three OSes on CPU (procedural +
import sources), and it exercises every core system.

| Task | Depends | Acceptance |
|---|---|---|
| C1 Providers: `blender-procedural`, `blender-process`, `gltf-inspect`, `file-import` | B3 | integration tests (skipped without Blender) produce GLBs that the reader parses |
| C2 `prop-3d` validation profile | C1 | checks in `docs/ASSET_QUALITY.md` §2, unit-tested on fixtures |
| C3 `godot-import` provider (log + files, not exit code) | C1 | real run on Godot 4.7.2 passes on a good GLB and fails on a broken one |
| C4 Packaging (Godot layout, LICENSES.md) | C2 | package written with checksums matching the manifest |
| C5 `asset run` end to end + UI: Assets page, asset detail (versions, stages, validation, provenance, viewer), Providers page | C1–C4 | **real** crate/barrel/rock built, processed, validated, Godot-verified and exported; recorded in HARDWARE.md |
| C6 `assetfurnace-pixal3d` source | C5 | one real image-to-3D run through the pipeline on the M1 (≈ 9 min), recorded |
| C7 Create page truthfulness: commands missing from the backend shown as unavailable | — | no empty forms |

**Exit:** real output generated/constructed, processed, inspected, validated, stored and exported.

## Milestone D — Broader coverage (in priority order)

1. **D1 `prop-3d-from-brief`**: image generation (FLUX.2 klein 4B via mflux on macOS; stable-diffusion.cpp
   elsewhere) → BiRefNet → Pixal3D / trellis.cpp. Requires approval for any new downloads.
2. **D2 trellis.cpp provider** (MIT; CUDA/ROCm/Vulkan/Metal/CPU): benchmark on M1 at 512 first.
3. **D3 Audio**: ACE-Step 1.5 music (installed) + ffmpeg processing and loudness/loop checks
   (ASSET_QUALITY §4: −1 dBTP, −24 LUFS ±2 default). SEGAN provider verified with a real build.
4. **D4 2D sprites/textures**: generation + BiRefNet + atlas packing + 2D checks (ASSET_QUALITY §4:
   block size, palette, tile repeat, anchor, colour space). PAGAN provider verified with a real build.
5. **D5 Characters**: Blender Rigify scripted rig + Quaternius CC0 animation retarget; ML rigging
   (UniRig/SkinTokens) as an optional NVIDIA worker.
6. **D6 Unreal packaging** + import checks via editor Python.
7. **D7 ComfyUI provider** with the hardening in `docs/SECURITY.md` §5.
8. **D8 Remote providers** (Meshy etc.) with per-run opt-in.
9. **D9 Steam AI-content disclosure export**: from each exported asset's provenance (provider, model,
   licence records), list which shipped assets were made or changed with generative AI, and how, as
   Steam's Content Survey asks. Deterministic compilers (KILN, PAGAN, SEGAN, Blender scripts) are listed
   as tools, not generative AI. Output: a Markdown/JSON report per release; the owner fills in the survey.

**Exit per category:** a complete, tested workflow with documented limits.

## Milestone E — Production polish
Previews and comparisons, resource scheduling, first-run setup wizard, upgrade guidance,
regression set and benchmarks, CI on three OSes.

## 6. Next task contracts

### B1–B5 + C1–C5 (the vertical slice)
1. **Objective:** make `prop-3d` real end to end on the reference machine.
2. **Files:** `backend/tools/core/*`, `backend/tools/lib/cli.py`, `app/assets/*`, `app/providers/*`, `components/asset-*`.
3. **Constraints:** stdlib Python; no downloads; cross-platform code paths; existing features unchanged.
4. **Non-goals:** AI generation beyond Pixal3D; Unreal; ComfyUI; remote providers.
5. **Acceptance:** Milestone B and C exit criteria.
6. **Verify:** `docs/TESTING.md` §2 commands + a recorded real run.
7. **Docs:** ARCHITECTURE status markers, HARDWARE measured runs, KNOWN_ISSUES, CHANGELOG, handoff.
8. **Outputs:** CLI commands, pages, tests, one exported package per recipe.
9. **Handoff:** `docs/AGENT_HANDOFF.md`.
