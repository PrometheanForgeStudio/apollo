# Roadmap

Updated 2026-12-28. What to build next for the game studio. It builds on `GAME_STUDIO.md` (engine
phases) and `PLAN_NEXT.md` (asset order and the owner's rules), and replaces neither.

Sources: an outside review of Apollo (a ChatGPT conversation of 2026-12-28) compared with the code.
"Missing" means a keyword search and the docs showed nothing, not a full code read. The order and the
"done when" lines are proposals the owner can change.

This is the short list. Every proposal from the review is in `STUDIO_BACKLOG.md`.

## Position

A local-first game studio that shows the content works in your game. It does not try to have the
best generator. Keep the three layers (web app, server, pipeline) and the engines and models as
replaceable tools. First users: solo developers, then developers already using agents, then small
studios. Not AAA.

## Next, in order

Items 1 to 4 are merged (apollo#62, #65, #67). Each row keeps its "done when" and says what is left.

| # | Work | Depends | Done when |
|---|---|---|---|
| 1 | Planted-bug benchmark on a throwaway clone of Dungeon Heart (done: two runs on easy bugs, one through Apollo's chat; nobody played the game) | apollo#62 | An agent gets a task with criteria and a broken rule; it finds the bug, fixes it in a set number of tries, the tests pass on the merged code, and the game exports. The report lists what was and was not checked. The person's saves are untouched |
| 2 | Sandbox for agents and build scripts: writable folders, environment, network, credentials (done on macOS for what agents write and for Godot and web game runs; open: the agent programs, Unity, Unreal, Linux, Windows) | - | A script that tries to read a file or reach a host outside its allowance fails, on macOS. `SECURITY.md` says what is still open |
| 3 | Repair limit and task dependencies (done for Apollo's tools; open: an agent running the engine itself isn't counted, and can mark a dependency with no branch done) | 1 | After the set number of failed tries a task shows as blocked, with its evidence; a task whose dependencies are open is not started |
| 4 | Tilesets and textures or materials (built: `tileset-2d`, `texture-pbr`; only made-up pictures tried, material maps estimated from brightness) | - | Each has a pipeline, checks and an import in a real Godot project |

Proposed next, for the owner to order:

- Acceptance criteria that run (built: a test reports each one, `GAME_STUDIO.md`; tried with omp
  on Kilo, not with npm, Unity or Unreal tests).
- Install `claude-agent-acp` from the app (built; `codex-acp` and `pi-acp` still by hand).
- `get_polyhaven` asks with an approval card before it downloads (built, owner's decision).

## Game loop

| Item | State |
|---|---|
| Task branches, diff review, run, screenshot, input, logs, tests, export | built |
| Acceptance criteria; results tied to the code they ran | built |
| Task dependencies | built; nothing starts ready tasks by itself |
| A limit on repair attempts, then "blocked" | built: three failed test runs |
| One record for tasks, runs, outputs and checks, with more states than todo/doing/done | missing |
| A check that the design is complete before building | missing |
| Playing the exported build as a last test | built: Godot builds for this machine and Vite web builds (`GAME_STUDIO.md`, "Playing the build") |
| Parallel tasks that cannot edit the same files | branches only |
| Labels on a change: tests passed, played, export checked, approved by a person | missing |
| Specialist agent roles | built (`GAME_STUDIO.md`, "The team"); one at a time; ready tasks can start themselves and are reviewed by a second agent |

## Assets

| Item | State |
|---|---|
| Versions, provenance, licence records, approval gates | built |
| 3D props, characters, rigging, animation, LODs, music, sound effects | built; quality unevenly proven |
| 2D sprites and atlases | built |
| Sprite sheets an engine can play | partly |
| Tilesets, UI pieces, textures and materials, VFX | partly: square tilesets and materials with estimated maps (`PIPELINES.md` §2q); no UI pieces, autotile or VFX |
| Environments, collision meshes | missing |
| Deeper checks on skinning, deformation and animation playback | partly |
| Knowing which assets to redo when a source changes | parents are recorded, nothing acts on them |

## Tools, safety and proof

| Item | State |
|---|---|
| Local or paid provider chosen per run, with consent | built |
| Automatic fallback and ranking by quality, time and cost | missing |
| Reuse of stage results keyed on inputs, tool and model versions | partly |
| Sandbox for agents and scripts | partly: macOS, build scripts, Godot and web game runs (`SECURITY.md`) |
| Each engine tested on each operating system before it is called supported | partly (`GAME_STUDIO.md`) |
| Measures: accepted results, time to a playable feature, human fixes needed, false successes | missing |

## Not now

- A large orchestrator or a new agent framework: prove one loop first.
- Moving task and run records to a database, until the files are shown to be unreliable.
- Switching providers automatically, and never to a paid or remote one without consent.
- New services such as a queue or event broker (the owner keeps the current runner).

## Risks

- Other tools also let agents run and play a game: that alone will not set Apollo apart.
- Apollo adds little over using the same tools by hand: the benchmark is how to find out.
- Local models may be too slow or weak on modest hardware.
- "Generated" read as "ready to ship", and licence claims taken as checked.

## Later: compare with other ways of working

After 1 to 3, build the same small feature with Apollo, by hand with Blender and Godot, and with a
hosted generator; measure time, failures, human fixes and cost. The review named Meshy, Ludo.ai,
Layer, Scenario and ComfyUI as neighbours. Its claims about them were not checked.

---

# Earlier roadmap: the asset studio (2026-12-18)

Kept as history. Its paths (`backend/`, `app/`) are from before the move to the current layout.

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
