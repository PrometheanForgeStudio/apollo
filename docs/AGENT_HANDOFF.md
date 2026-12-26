# Agent handoff

Last updated: 2026-12-25 (Claude Code). Sections below the next one describe the app before the move and
use old paths (`backend/`, `app/`, `lib/server/`).

**Start here: `docs/PLAN_NEXT.md`** (what is next, the owner's rules, open decisions).

## 2026-12-26: the rest of blender-kiln (branch `feat/kiln-full-parity`, on `fix/change-feedback`)

- `tools/kiln/` (scripts copied from blender-kiln 3.0.0), `tools/core/{outputs,finishes,polyhaven,
  threemf}.py`, `packages/pipeline/skills/`. The list of what is and is not ported is in
  `docs/KILN_PARITY.md`.
- Verified on macOS arm64 with Blender 5.3: pipeline and server tests, ruff, web lint, i18n,
  typecheck and build; in Chrome: import from the project, pinned note with screenshot, renders,
  UV and print checks, STL and FBX downloads, a finish and its switcher; a script over MCP that
  listed and read skills, created a model, was refused approval, and got the renders after a
  person approved.
- Real agent: Apollo's assistant with `qwen3:8b` created an asset and queued a model script, but
  did not read the skills and made up texture ids. Scripts that do not parse are now refused.
- A fresh Claude sub-agent, with only the MCP server (a small script as its client), followed the
  skills through create, review and one change. Its findings are fixed (script log, the second gate,
  error reasons, manifest size, lineage, view order); the fixes were not run past an agent again.
- Not verified: another harness with its own MCP client, a Poly Haven download, the Duplicate, photo
  projection, LODs and web copy buttons in the browser, FBX/USDZ in the programs they are for, a
  printed part, Windows and Linux.

## 2026-12-26: first real agent on the change loop (branch `fix/change-feedback`)

- Apollo's assistant with `qwen3:8b` on Ollama (macOS, 16 GB), one note ("30% taller, keep the
  width"), three tries. It called `list_notes` and `change_model` by itself each time and **never
  produced a working change**: it looked objects up by a guessed name, asked for a version that
  does not exist, then picked the failed one. The first script failed in Blender; the other two
  calls never ran a script.
- Fixed from it: the script's error reaches the person and the agent. Not seen with a real model:
  whether one corrects itself from that error.
- Not tried: a larger local model, a hosted model, outside agents. External ACP agents in Apollo's
  chat get only the read tools, so they cannot call `change_model` there.

## 2026-12-26: the change loop (branch `feat/change-loop`)

- `tools/core/notes.py` (a note's state is read from the versions made for it), pipeline `change-3d`,
  `blender_scripts/apply_change.py`, `components/studio/change-notes.tsx`.
- The script gate is the stage id `change`: `api.decide_gate` and `commands.build_args` keep tokens
  and the command runner from approving it. An agent with its own shell on the server is not held
  back by either.
- Verified on macOS arm64, Blender 5.3: pipeline and server tests, ruff, web lint, i18n, typecheck,
  build; a procedural barrel changed from the command line and, in Chrome, pin, script card,
  approval, before and after.
- Not verified: a model writing the script (assistant or outside agent), Windows, Linux, a model
  that was imported or generated.
- Open: screenshots on notes, rigged characters, prop sheets. The disclosure counts every change
  script as AI, whoever wrote it. A script's licence record is Blender's: one that brought in
  outside files would not be noticed.

## 2026-12-26: asset workspace (branch `feat/asset-workspace`, on top of apollo#19)

- `lib/studio/three-view.ts` (scene, shading, views) and `components/studio/glb-view.tsx`. The Draco
  decoder is in `apps/web/public/draco`: copy it again when three.js is updated.
- Verified in Chrome with a Draco, rigged, animated test model: loading, compare (slider, side by
  side), clay, size, bones. Not verified: meshopt, spot fix picking after the rewrite, a real asset.

## 2026-12-26: projects are folders (branch `feat/project-folders`)

- ADR 0008. Plan for the rest: `docs/KILN_PARITY.md`.
- Publishing (`tools/core/publish.py`, `asset publish`) copies a package into the game folder.
  Not tried in a real engine project.
- Each tab sends `?project=`; agents, the assistant and MCP calls without it use the last opened.
- `PUT /api/studio/projects/{name}` is gone: `POST /api/studio/projects/open` replaces it.
- Verified on macOS arm64: pipeline tests, server ruff and pytest, web lint, i18n, typecheck and
  build; open folder, switch and publish in Chrome with a stand-in package.
- Not verified: a real pipeline run to publish, any engine, Windows, Linux, Docker, the library
  import in the browser, an outside agent in a project folder.
- Open: adding model files already in the folder as assets. The Models page still reads the global
  `source-assets/models`.

## 2026-12-26: parity finished, AssetFurnace removed (branch `feat/finish-parity`)

- Worktree: `../worktrees/apollo-finish-parity`. What was and was not ported:
  `FEATURE_PARITY.md` "Finished"; how it works: PIPELINES §2o and §2p. Licence limits are now
  warnings the user approves (`AGENTS.md` rule 4, ADR 0004).
- Verified on macOS arm64: pipeline and server tests, ruff, web lint/typecheck/build; a barrel run
  with quads, baked levels, web copies and a Godot check; a SkinTokens rig with walk, then moved
  joints; the pinned gltfpack; headless Blender helpers on Blender 5.3; an add-on installed and run
  as a prop; the add-on and approval screens in headless Chromium.
- Not verified: any weights of Stable Fast 3D, Hunyuan3D, Qwen-Image or FLUX.2 on stable-diffusion.cpp;
  live Blender helpers; Windows, Linux, NVIDIA, AMD.
- `~/assetfurnace` was deleted on 2026-12-26 with the owner's approval. Apollo had no links into it;
  its model files were hard links and stay. Upstream: github.com/Bingeljell/image-to-3dlab, `019edc4`.

## 2026-12-26: Models & tools page (branch `feat/models-and-tools`)

- "Providers" is now "Models & tools" at `/tools/`; `/providers/` forwards in the browser. Tabs:
  Engines, Downloads, Apps. The API routes and code still say "providers".
- `studio/connected.py` lists only apps to start or open; models and tools belong to the pipeline.
- Verified on macOS arm64: web lint/i18n/typecheck/build, server pytest and ruff, pipeline tests, and
  the redirect and Apps tab in headless Chromium against a temporary data folder.

## 2026-12-26: rights of imported files (branch `fix/import-rights`)

- A declared `not-applicable` or `commercial-clear` is recorded as `conditional`, "declared by the
  user, not verified". Only brush masks Apollo makes stay `not-applicable` (`made_in_apollo`).
- Every form that asks for a licence also takes a note. Unused concept-image licence removed.
- Decided by the owner: blocked licences stay warnings; packaging and export are not stopped.
- Versions made before this keep their old records.
- Verified on macOS arm64: pipeline tests, server ruff and pytest. Not tried in the browser.

## 2026-12-26: interrupted runs (branch `feat/recover-jobs`)

- How it works: ARCHITECTURE, the paragraph on runs (`studio/runs.py`, `tools/lib/runjob.py`).
- Verified on macOS arm64: server pytest and ruff, pipeline tests, and a real procedural crate run
  killed with SIGKILL and with SIGTERM, then finished by a new process.
- Not verified: a real reboot, Windows, Linux, the VS Code `subProcess` setting. No web code changed.
- Not done: benchmark and validate runs are not queued again.
- The version lock is an operating-system lock (`tools/core/storage.py`). A run started by older
  code holds none, so let runs finish before updating.
- Tried in Docker Compose: a restart mid-run queued the run again. The image has no FFmpeg, Blender
  or Godot.
- Decided by the owner: keep this runner, no Redis or job library.

## 2026-12-26: pipeline interpreter (branch `fix/pipeline-python`)

- The server runs the pipeline with its own Python, not `python3` from `PATH`, and logs why a studio
  request was refused.
- Verified on macOS arm64: ruff, server pytest, both failing commands with `/usr/bin` first on `PATH`.
- Not confirmed: that Apple's Python 3.9 caused the 400s the owner saw; their server's log did not say.

## 2026-12-25 (latest): progress of pipeline runs (branch `feat/job-progress`)

- Worktree: `../worktrees/apollo-job-progress`. How it works: PIPELINES "Progress and time estimates".
- Verified on macOS arm64: pipeline and server tests, ruff, web lint/i18n/typecheck/build, and one
  real Pixal3D prop run watched in the browser. FLUX step output was checked on saved log formats only.
  Not tried: Windows, Linux, TRELLIS.2.
- Three real runs of the same barrel picture: the mesh stage took 36, 29 and 30 min against about 7 usual.
  Its high-resolution shape steps took 816, 822 and 850 s, so the object is most likely heavy for the
  engine; memory (16 GB Mac, swap high in all) may explain the slower texture steps of the first.
- The estimate is therefore weak for mesh generation: past times cannot tell a light object from a heavy
  one. The "at least" floor from the engine's own time never exceeded the true remainder in the second
  and third runs, and was often well short of it.
- In the first two runs the bar, filled by time, stopped for about 20 min. It now follows the engine's
  parts and steps. In the third run it never went back and stood still for 156 s at most; it ran up to
  about 13 points ahead of the time actually spent early on and 8 behind near the end. That run was
  checked through the API's data, not on screen.
- Not done: a wait estimate for queued runs; step output from Pixel Match and the Blender scripts.

## 2026-12-25: full control over MCP (branch `feat/mcp-full-control`)

- Decision 0007; worktree `../worktrees/apollo-mcp-full-control`.
- Verified on macOS arm64: server pytest, web lint/i18n/typecheck/build, and an MCP round trip with
  the real pipeline (create, plan, upload, run a command, read its log, delete).
- Not verified: a real agent program as the client; the new checkbox in a browser.
- Not done: the chat's external agents still get a read-only token.

## 2026-12-25: feature parity, phases 1 to 4 (branch `feat/feature-parity`)

- Plan and status: `docs/FEATURE_PARITY.md`. Worktree: `../worktrees/apollo-feature-parity`.
- Engine for this Mac: `~/apollo/engines/pixal3d.cpp` (built by `tools.core.pixal3d_setup`; the
  weights were hard links to AssetFurnace's, and stayed when it was deleted).
- Verified on macOS arm64: pipeline and server tests, ruff, a real Pixal3D run.
- Not verified: web checks (no web code changed), setup from a fresh download, Windows, Linux.
- Phases 1-3 are committed (not pushed). Phase 4 started: Pixel Match. See `docs/FEATURE_PARITY.md`.
  Front + back added.
  Four views and spot fix added.
  Picture brush added.
  Skins done (PIPELINES §2h). Phase 5: TRELLIS.2, the model manager and Roblox export (PIPELINES §2i; checked in Blender, not imported into Roblox Studio, which is not on this Mac).
  Hunyuan3D opt-in (PIPELINES §2j): no weights, port or environments were downloaded. This Mac's
  timezone is Europe/Lisbon; do not run it here unless the owner says they are outside the territory
  the licence excludes.
  Quadrupeds done (PIPELINES §2k): one real dog, Godot check passed. Not tried: a cat or other shape,
  a front-on picture, a skin of an animal.
  Real skin run (two-view rigged character, macOS): mesh, weights and motions byte-identical, Godot
  check passed. Not tried: a skin of a prop, of a one-view model or of a spot-fixed version. Still open from phase 2: retopology and
  LOD normal maps.
  Hero face done (PIPELINES §2l): one real run passed validation; the collar join is ragged.
  Neck cut by hand is done (`neck_cut`, `graft_version`); a skin-to-shirt jagged edge remains.
  Models and dependencies installs system programs (brew/winget), the AI environment and
  blender-kiln (`tools/core/system_packages.py`, `kiln_setup.py`). No package-manager install was
  run (everything is already on this Mac); winget and Linux are untested.
  2D sprites done (PIPELINES §2m): pixel grid recovery, XPixel redraw, SVG, parts for animation.
  Owner's rule for parts: make the whole picture first and draw each part whole from it; never cut
  parts out of it. Next there: parts for pixel art, then rig/walk cycles. Music/SFX,
  textures and VFX have no pipeline yet. `Limbicnation/pixel-art-lora` was tried and not used (no
  closer to a real grid than plain FLUX on three prompts); it is still in the Hugging Face cache.
- `apollo_check.gd` logs `!is_inside_tree()` on every Godot check (older than this work).

## 2026-12-25 (later): browser test pass and fixes (not committed)

- Drove the built app with headless Playwright against a scratch `HOME` and data folder; fixes are
  in `CHANGELOG.md`. Checks green on macOS arm64: web lint/i18n/typecheck/build, server ruff and
  pytest, pipeline unittest.
- `prop-3d-from-brief` run for real from the CLI with cached weights (FLUX 24 s, BiRefNet 9 s,
  Pixal3D 1958 s). Its mesh came out crumpled by decimation; with `rebuild.py` the same raw mesh
  imports to a clean 20k-triangle `exported` version (process 29 s). `upright.py`
  corrects the barrel's 22.5 degree lean. Irregular shapes (the procedural rock at seed 7) can be
  tilted by it; `upright=no` turns it off. Only one real AI mesh has been tried.
- Not exercised: assistant with a model, MCP, a live Kiln Studio, Meshy (remote resume has a
  fake-provider test only), Unreal, Unity, Windows, Linux.

## 2026-12-25: moved onto prometheus-shadcn (branch `feat/prometheus-template`, not committed)

- Layout, decisions and removed features: `docs/ARCHITECTURE.md` §1 and `CHANGELOG.md`.
- Verified on macOS arm64: server pytest, pipeline tests (only `RealCharacterRigTest` fails, it needs
  `/tmp/char_in.glb`), typecheck, build, and in a headless browser a procedural crate from brief to
  export with real Blender and Godot.
- Not verified: the Docker image, CI, external agents against a real agent program, Windows and Linux,
  Unreal/Unity, remote providers.
- Open: Apollo's page text is English only (nav labels go through i18n); no web unit tests;
  `site/` still describes the old app.

## Current state

## Session 18 (2026-12-21): Approval gates & multi-engine pipeline (+ Unity)

- **Backend:** `backend/tools/core/engines.py` (`Engine` dataclass, lazy registry `get()`,
  `engine_tail_stages()` building import check → verdict → package) now includes **Unity 6**
  alongside Godot/Unreal/generic; `backend/tools/core/providers/unity.py` (`unity-import`,
  `engine.import-check.unity`) and `backend/tools/core/validation.py`
  `validate_unity_import` added. `backend/tools/core/approvals.py` (gate state machine
  `pending / approved / rejected`, `set_approval`/`approval_state`/`pending_approvals`).
  `pipeline.py` `run()` pauses at unapproved gates with status `awaiting-approval` (exit 0, not
  a failure); `asset resume` continues once every pending gate is decided; `plan()` reports
  each gate's state. Dependency-aware skipping: when an input-producing stage is skipped
  (engine not installed), dependent optional stages (engine-check) are skipped too instead of
  failing. `pipelines.py` reworks `prop-3d` and `character-3d` to use `engines.engine_tail_stages`;
  `validate` has `approval="after"`, `package` has `approval="before"`; from-brief `source` has
  `approval="after"`.
- **CLI:** `asset approve <id> <version> <stage> --approve|--reject [--note] [--json]` and
  `asset approvals [--asset <id>|--all] [--version] [--json]`; awaiting-approval counts as completed
  (exit 0).
- **Frontend:** `lib/studio-types.ts` gains `Approval` plus `approval`/`approval_state` on
  `StageState`/`PlanRow` and `awaiting-approval`/`rejected` on `VersionStatus`; new API routes
  `POST /api/assets/[id]/approve` and `GET /api/approvals`; new `Approvals` page (`app/approvals/`),
  `ApprovalRow` component (`components/studio/approvals.tsx`), approval chips + decide buttons wired
  into the asset page stage timeline, and an "Approvals" entry (with pending count badge) in the
  sidebar.
- **Verification:** Python `test_core` + `test_regression` + provider/assets/security/pipeline
  suites 99/100 OK (single failure is pre-existing environmental `RealCharacterRigTest` needs
  `/tmp/char_in.glb`); Unity engine tail verified end-to-end (engine-import + engine-check
  skipped when Unity absent, package → `exported: True`); `tsc --noEmit` exit 0; ESLint 0
  errors on touched files; `npx vitest run` 37/37; `npx next build` exit 0.

## Next steps

1. Build approvals dashboard UI (`app/approvals/page.tsx`) — done this session.
2. Approval row component (`components/studio/approvals.tsx`) — done this session.
3. Wire approval chips/buttons into `app/assets/[id]/page.tsx` stage timeline — done this session.
4. Run `npm run typecheck && npm run lint && npx vitest run && npx next build` for frontend — pass.
5. Update `docs/PIPELINES.md`, `docs/ARCHITECTURE.md`, `docs/AGENT_HANDOFF.md`, `CHANGELOG.md` — done this session.
6. Commit everything on `feat/contract-tests`.

- **Milestone A: done.** Docs, research, ADRs 0001–0006.
- **Milestones B and C (the `prop-3d` vertical slice): built and verified on macOS arm64.** The owner asked
  to "restructure or redo parts of the app to match the goal", which lifted the implementation pause.
  - Core in `backend/tools/core/`: hardware, licensing, providers (+ registry), assets (library), pipeline
    (engine), pipelines (`prop-3d` definition + package stage), validation, glb reader, procs, locate, storage.
  - CLI: `hardware`, `provider`, `pipeline`, `asset` domains (see `docs/DEVELOPMENT.md` §2).
  - Web app restructured around assets: `/` Studio home, `/assets`, `/assets/new`, `/assets/[id]`,
    `/providers`; `/create` redirects. Old create wizard and quick-create removed.
  - A real crate goes brief → Blender → processing → validation → Godot import → package (`exported`) from
    both the CLI and the browser. KILN `bean` (skinned) also reaches `exported`.
- **Found and fixed while testing in the browser (session 3):** jobs ignored their argv, light jobs never
  launched, jobs never completed; new-asset page re-planned in a render loop. Viewer issues (KNOWN_ISSUES #16–18):
  `components/model-viewer-three.tsx` retired in favor of `components/studio/glb-view.tsx` (plain three.js 0.168,
  runs under React 19 without `@react-three/fiber` or `@react-three/drei`); `components/model-viewer.tsx`
  deleted (unused); `components/turntable/` removed with it.

## Session 4 (2026-12-18): thumbnails, interrupted versions, deny-list, CI

- **#19 Preview thumbnails** (KNOWN_ISSUES #19): new Blender script
  `backend/tools/core/blender_scripts/preview_thumbnail.py` renders a square transparent PNG from the processed
  mesh; `BlenderThumbnail` provider (`render.preview.png`) runs as an optional stage in `prop-3d`;
  `AssetCard` renders the thumbnail served from `/api/assets/<id>/file` with the Box icon as fallback.
- **#20 Interrupted versions** (KNOWN_ISSUES #20): `Library.interrupted()` flags a `running` version whose lock's
  owner process is gone (`_pid_alive` in `storage.py`); exposed on `asset show`/`asset list` and surfaced in the UI
  as an amber "Interrupted" badge with a Resume button. `asset resume` already recovers it.
- **#3 Licence deny-list** (KNOWN_ISSUES #10): extended `BLOCKED_MODELS` in `backend/tools/lib/licences.py` with the
  disqualified models from `docs/RESEARCH/LICENSING.md` §3 (BRIA RMBG-2.0/rembg default, HY-Motion, AudioX,
  TangoFlux, MMAudio, Woosh, ThinkSound, F5-TTS, XTTS-v2, Higgs Audio v3, VibeVoice, IndexTTS2, YuE/YuE2,
  MoMask/MotionGPT/T2M-GPT/HumanML3D/AMASS-trained, Kimodo-SMPLX-RP, Gaea Community, Tripo/Meshy free-tier).
- **#4 CI workflow** (KNOWN_ISSUES #13): `.github/workflows/ci.yml` — GitHub Actions matrix on ubuntu/windows/macOS
  running `typecheck`, `lint`, `vitest`, `next build`, and Python unit tests.

**Note:**
- `backend/tools/core/cli.py` was accidentally truncated during this session and reconstructed; `registry` and
  `pipelines` are now in scope for `asset run|resume`/`pipeline plan`. Verified working.

## Session 16 (2026-12-20): Library source-assets root now browsable

- **Library top-level `source-assets` folder:** clicking it returned 403 “Not readable”. `resolveReadable`
  in `lib/server/paths.ts` only matched `relative.startsWith("source-assets/")`, so the bare folder name
  `source-assets` (sent by the Library breadcrumb as `dir=source-assets`) fell through to the repo-relative
  branch, resolved against `<game repo>/source-assets` (missing), returned `null` → 403. Fix: handle
  `relative === "source-assets"` directly, resolving against `sourceAssetsDir()` (`~/apollo/source-assets`,
  verified readable) and rejecting when it is missing or not a directory.
  - `lib/server/paths.ts`: added the bare-`source-assets` branch before the `source-assets/` prefix branch;
    uses `statSync` with a try/catch so a missing root returns `null` (403) rather than throwing.
  - `tests/security.test.ts`: added “allows reading the bare source-assets root folder” vitest case
    (now 10 cases).
  - `CHANGELOG.md`: Unreleased → Fixed entry.
- Verification: `npm run typecheck` exit 0; `npm run lint` 0 errors on touched files;
  `npx vitest run tests/security.test.ts` 10/10 pass; `next build` 0 errors (unchanged code path).

## Session 17 (2026-12-20): Agents screen improvements

- Agents list page (`app/agents/page.tsx`): rewritten to match the rest of the Studio —
  `useProjectUrl()` for `?project=` scoping, normal header with conversation count,
  Collapse/Compose toggle for `AgentComposer` moved out of `PageHeader` into its own
  section; each thread card shows a runner chip (Claude Code / OpenCode / omp / Hermes),
  turn count and started-ago time; delete dialog wired to `DELETE /api/threads/<id>`.
  Removed unused `Link`/`Search`/`toast` imports.
- Agent detail page (`app/agents/[id]/page.tsx`): summary strip under the header showing
  agent, role, mode, turns, started time, and a "Compare group · side by side" row when
  the thread belongs to a side-by-side comparison.
- `components/agent-composer.tsx`: accepts a `className` prop so the list page can hide it.
- Verification: `tsc --noEmit` exit 0; ESLint on touched files 0 errors; `npx vitest run`
  37/37 pass; `npx next build` Errors: 0.

## Session 2 (2026-12-18): KILN, PAGAN, SEGAN

- Owner asked to add https://kiln3d.dev/, https://pagan.top/, https://segan.top/ as backends/integrations.
  This was taken as approval for that piece only; the rest of the implementation pause still stands.
- Added `backend/tools/core/providers/textart.py` (providers `kiln3d`, `pagan`, `segan`, registered in
  `default_registry()`), `backend/tools/tests/test_textart.py` (13 tests: 6 contract, 3 real KILN builds,
  2 real PAGAN builds, 2 real SEGAN builds; pass here), Integrations entries in `lib/server/integrations.ts`,
  `docs/RESEARCH/text-compilers.md`,
  capability rows in INTEGRATION_CONTRACT, KNOWN_ISSUES 14–15.
- kiln-gen 0.35.0 already installed (pipx). PAGAN (pagan-gen 0.23.0) and SEGAN (segan-gen 0.17.2) now
  installed via pipx (owner OK given). Real builds verified end to end: PAGAN sprite sheet 16×16 RGBA +
  manifest; SEGAN sfx WAV + manifest.
- Not done: MCP servers for agent threads (`kiln-gen mcp --project <dir>`). It needs a decision on which
  folder each tool's project lives in (likely inside the game repo → ask first).

- gamedev-skills review: the 82 skills were already installed in the game repo. With the owner's OK:
  updated them to `47ad654` (files + `skills-lock.json`, hashes computed with the algorithm in the
  `skills` CLI README and checked against its test vectors and all 80 old entries), and rewrote the game's
  `docs/06-technical/skill-catalog.md` for Unreal. Both are uncommitted in the game repo (branch
  `atlas-clothes`, alongside the owner's own uncommitted work). In Apollo: ASSET_QUALITY §4 checks and
  roadmap D9 (Steam disclosure).

## Verification evidence (session 4, this machine)

| Check | Result |
|---|---|
| `npm run typecheck` | pass |
| `npm run lint` | exit 0 (warnings only) |
| `npx vitest run` | 21/21 |
| `npx next build` | Errors: 0 |
| Python unittest | 53 tests OK (48 original + 5 interrupted-version tests), including real Blender 5.3 + Godot 4.7.2 crate run |
| `.github/workflows/ci.yml` | valid YAML; `package-lock.json` present for `npm ci` |
| deny-list patterns | all 24 new blocked models blocked; FLUX.2-klein-4B, BiRefNet, Kokoro-82M, trellis.cpp, Pixal3D, Blender clear |

The browser test from session 3 wrote only to a scratch library, never to `~/apollo/source-assets` (the game's folder).

## Next steps (in order)

1. Done this session (owner said yes): retired `model-viewer-three.tsx` + `model-viewer.tsx` + `turntable/`,
   standardized on `glb-view.tsx` (plain three.js 0.168) under React 19.
2. C6 done: `lantern-prop-076553 v0001` → `exported` via `prop-3d` `source=image` (Pixal3D 581.74s → Blender 13.24s → Godot 8.36s;
   total 604.84s); recorded in `docs/RESEARCH/HARDWARE.md` §4.
3. Preview thumbnails for asset cards (KNOWN_ISSUES #19) — done.
4. Showing interrupted versions (KNOWN_ISSUES #20) — done.
5. Licence deny-list (KNOWN_ISSUES #10) — done.
6. CI workflow (KNOWN_ISSUES #13) — done.
7. Commit everything; update `CHANGELOG.md` and `docs/AGENT_HANDOFF.md` (this session). — done
   (committed on `main`/`feature/improvements` at `7a8e2b6`; session-4 work incl. `7ceba15` is an
   ancestor of HEAD; working tree clean.)
8. Milestone D per `docs/ROADMAP.md`.
   - D9 Steam AI-content disclosure (roadmap D9): `backend/tools/core/disclosure.py` +
     `asset disclosure` CLI command + `test_disclosure.py` (6 tests). JSON + Markdown report;
     Pixal3D flagged generative_ai, Blender/Godot/file-import listed as deterministic tools.
     Verified against the real C6 export (`/tmp/apollo-c6-lib/lantern-prop-076553 v0001`).
   - D1 `prop-3d-from-brief` — done: `mflux-flux2` (image.generate, FLUX.2 Klein 4B, Apache-2.0),
     `birefnet` (image.remove-background, BiRefNet, MIT) providers + `prop-3d-from-brief` pipeline;
     end-to-end verified on scratch library `/tmp/d1-lib` (`d1-crate-from-brief-bf0e1d v0001`
     → exported, Godot passed, concept 26s, cutout 8.6s, Pixal3D 1030s). MFLUX flagged generative_ai.
     mflux + torch/MPS were already present in `~/.venv/mlx315/bin`; BiRefNet weights cached at
     `~/.u2net` — no new downloads needed.
   - D6 Unreal import check — done: `engine.import-check.unreal` wired into `prop-3d`,
     `prop-3d-from-brief` and `character-3d` — `engine=unreal` runs `unreal-import` then
     `_unreal_verdict`, package marked engine-verified; `validate_unreal_import` profile +
     tests added. `unreal-editor` is never started or downloaded (`not-installed` until
     `APOLLO_UNREAL` points at it).
   - Milestone E first-run setup wizard — done (session 11, no downloads): `/setup` scans the machine
  via `/api/setup/scan` (hardware + provider readiness), validates a game-repository root via
  `/api/setup/validate`, creates the project via `/api/projects`, then reports "Set up complete" and
  links to the assets library.
  - `app/api/setup/scan/route.ts`, `app/api/setup/validate/route.ts`: new setup API routes.
  - `lib/setup.ts`: pure `validateRepoRoot` (exists + is directory, `~` expansion), unit-tested.
  - `app/setup/page.tsx`: scan → repository → review → done wizard UI.
  - `components/app-sidebar.tsx`: Setup entry added to the Setup group.
  - `tests/setup.test.ts`: 6 vitest cases for `validateRepoRoot`.
  - Verified: `npm run typecheck` pass; `npm run lint` exit 0 (warnings only); `npx vitest run` 27/27;
    setup page loads and reaches "Set up complete" in a real headed browser tab against
    `http://127.0.0.1:4851/setup`.

- Milestone E regression set — done (session 11, no downloads): `backend/tools/tests/test_regression.py` with 2 pinned prop-3d runs (crate, barrel, procedural source, real Blender 5.3 + Godot 4.7.2) asserting completed/exported/validation-pass/manifest sha, plus a per-run timing baseline recorded in `test_regression.baseline.json` (2× baseline = flaky-regression flag). Skipped when Blender/Godot absent.
  - Verified: `PYTHONPATH=. python3 -m unittest tools.tests.test_regression` 2/2 OK; full suite 85 tests, only the pre-existing environmental `RealCharacterRigTest` failure.
- Milestone E benchmark command — done (session 11, no downloads): `python -m tools benchmark run <pipeline>` runs a pipeline once in a temp library and records wall time + peak child RSS; results appended to `benchmark_baseline.json`. Verified on crate (7.62 s / 829.55 MiB) and barrel (7.18 s / 830.62 MiB); measured runs added to `docs/RESEARCH/HARDWARE.md` §4.
- Milestone E upgrade guidance — done (session 11, no downloads): `python -m tools upgrade check` compares installed tool versions (node, python, blender, godot, ffmpeg) against `docs/DEVELOPMENT.md` §1 minimums; 13 unit tests for version parsing/comparison. Verified on this machine: all minimums met.
- Milestone D install contract — done (session 11, no downloads): `trellis-cpp`, `ace-step`, `comfyui`, `meshy` now expose `install_hint` and `install()` so the Providers page "Install provider" button works. `trellis-cpp`/`ace-step`/`comfyui` refuse to download (user installs externally); `meshy` is online-only — nothing to install locally, just set `MESHY_API_KEY` and opt in per run.

- Remaining D tasks need owner approval before any download: D2 (trellis.cpp ≈ 16.5 GB),
  D7 (ComfyUI), D8 (Meshy — online-only, no local install; needs your MESHY_API_KEY).

## Session 7 (2026-12-19): Milestone D — remaining providers implemented (no downloads)

- `backend/tools/core/providers/trellis.py`: `trellis-cpp` (http, `mesh.generate.from-image`),
  localhost-only server; never starts or downloads anything; `not-installed` until the server is up.
- `backend/tools/core/providers/ace_step.py`: `ace-step` (python-worker, `audio.generate.music`),
  local ACE-Step 1.5; `not-installed` until the binary/weights are present.
- `backend/tools/core/providers/ffmpeg_audio.py`: `ffmpeg-audio` (local-process, `audio.process`) —
  loudness/true peak per ASSET_QUALITY §4; `not-installed` until ffmpeg/ffprobe are on PATH.
- `backend/tools/core/providers/twod.py`: `2d` (local-process, `image.pack.atlas` + `image.check.2d`) —
  block size, palette, tile repeat, colour space; Pillow optional.
- `backend/tools/core/providers/unreal.py`: `unreal-import` (engine, `engine.import-check.unreal`).
- `backend/tools/core/providers/comfyui.py`: `comfyui` (http, localhost-only, `--offline`, no Manager,
  safetensors/GGUF only — SECURITY.md §5).
- `backend/tools/core/providers/meshy.py`: `meshy` (remote=True, per-run opt-in, MESHY_API_KEY).
- `backend/tools/core/providers/__init__.py`: all seven registered in `default_registry()`; generative_ai
  flags set for trellis-cpp, ace-step, comfyui, meshy.
- `backend/tools/core/validation.py`: `validate_2d` + `validate_audio` profiles added to `PROFILES`.
- `docs/INTEGRATION_CONTRACT.md`: pagan/segan marked verified; provider→capability map added.
- Verification: `npm run typecheck` pass; `npm run lint` exit 0; Python unittest 75 tests — 74 pass,
  1 pre-existing environmental failure (`/tmp/char_in.glb` from session 5), unrelated to this session.

## Session 6 (2026-12-19): Milestone D — PAGAN/SEGAN real-build verified (KNOWN_ISSUES #14–15)
  - `backend/tools/core/providers/textart.py`: added `TextArtCompiler._after_init` hook; `Pagan` uses it
    to create a default palette after `pagan-gen init` so `build` works (was failing E001). Updated
    PAGAN/SEGAN `requirements.evidence` from "unverified" to measured on macOS arm64; licence records
    now state the code LICENSE was read (Apache-2.0).
  - `backend/tools/tests/test_textart.py`: added `PaganBuildTest` (sprite build → PNG; refuses to run
    without a source) and `SeganBuildTest` (sfx build → WAV; FREESOUND_API_KEY scrubbed). 13 tests,
    all real where the tool is installed; all pass.
  - Verification: `npm run typecheck` pass; `npm run lint` exit 0 (warnings only); `npx vitest run`
    21/21; Python unittest 69/70 OK — the single failure (`test_core.RealCharacterRigTest`) is
    environmental (`/tmp/char_in.glb` from session 5 not present on this checkout), unrelated to this
    session's changes.

- Session 5 (2026-12-19): Milestone D — D1, D9, D5

- **D1 `prop-3d-from-brief` — done:** `mflux-flux2` (image.generate, FLUX.2 Klein 4B, Apache-2.0) +
  `birefnet` (image.remove-background, BiRefNet, MIT) providers + `prop-3d-from-brief` pipeline; end-to-end
  verified on scratch library `/tmp/d1-lib` (`d1-crate-from-brief-bf0e1d v0001` → exported, Godot passed,
  concept 26s, cutout 8.6s, Pixal3D 1030s). MFLUX flagged generative_ai. No new downloads needed (mflux +
  torch/MPS already in `~/.venv/mlx315/bin`; BiRefNet weights cached at `~/.u2net`).
  - Files: `backend/tools/core/providers/mflux.py`, `providers/birefnet.py`, `ai_scripts/birefnet_cutout.py`,
    `tools/lib/ai_defaults.py`, `pipelines.py`, `tests/test_d1.py` (4 tests).
- **D9 Steam AI-content disclosure — done:** `backend/tools/core/disclosure.py` + `asset disclosure` CLI +
  `test_disclosure.py` (6 tests). JSON + Markdown report; Pixal3D flagged generative_ai, Blender/Godot/
  file-import deterministic tools. Verified against the real C6 export.
- **D5 `character-3d` — done:** import mesh → skin-safe cleanup → Blender Rigify rig → validate → Godot
  engine check → package. No downloads (Blender 5.3 + built-in Rigify).
  - `backend/tools/core/blender_scripts/rigify_character.py`; `backend/tools/core/providers/rigify.py`
    (`blender-rigify`, `mesh.rig` capability, deterministic, not generative_ai);
    `backend/tools/core/validation.py` (`validate_character_3d`, adds required `skin.present` check);
    `backend/tools/core/pipelines.py` (`character-3d` pipeline); registered in `default_registry()`.
    `mesh.rig` capability added to `docs/INTEGRATION_CONTRACT.md`.
  - Tests: `test_core.py` — `CharacterValidationTest` (rigged passes / unrigged fails) +
    `RealCharacterRigTest` (real Blender rigify run → `exported`). All 36 tests pass.
- Verification: `npm run typecheck` pass; `npm run lint` exit 0 (warnings only); `npx vitest run` 21/21;
  Python unittest 36 tests OK (was 34 original + 2 new), including real Blender 5.3 + Godot 4.7.2.

## Session 9 (2026-12-19): Milestone E — previews and comparisons

- Asset page gains a **Compare** tab: `components/studio/version-compare.tsx` (`VersionCompare`) shows any two processed
  versions of an asset side by side, each with its GLB viewer, file size and stage/provider line, driven by two version
  pickers. Fetched on demand (full version records via `/api/assets/<id>/versions/<version>`).
  - `app/assets/[id]/page.tsx`: `Compare` tab added to the existing Tabs; controlled tab state; version records loaded on
    first open of the compare tab.
  - Verified in a real headed browser tab against the dev server at `http://127.0.0.1:4851/assets/oak-crate-compare-9ece3e`
    (two real exported versions, v0001 crate + v0002 barrel): Compare tab loads, both pickers show v0001/v0002, two side-by-side
    GLB viewers mount, "against" selector present, no console errors.

## Session 10 (2026-12-19): Milestone E — resource scheduling

- Jobs list page (`app/jobs/page.tsx`) now shows each queued heavy job's place in line ("number N in line"), matching the header's running/waiting count. Heavy work runs one job at a time; `runQueuedNow` and `cancelJob` already act on queued jobs.
  - `lib/server/jobs.ts`: `listJobs` computes `queuePosition` for queued heavy jobs (oldest first).
  - Verified in a real headed browser tab against `http://127.0.0.1:4851/jobs`: 19 queued + 1 running prop-3d runs rendered "number 1 in line" through "number 12 in line" matching "1 running, 12 waiting" (the rest completed during the page load).

## Session 12 (2026-12-19): asset deletion

- **Asset deletion** (CLI + UI): removes an asset directory and every version and artifact from the
  library. Permanent; exports copied to a game repo via `asset export --to` are untouched (Apollo never
  writes there).
  - `backend/tools/core/assets.py`: `Library.delete(asset_id)` validates the id (rejects path escape),
    raises `AssetNotFound` when missing, then `shutil.rmtree`s the asset directory.
  - `backend/tools/core/cli.py`: `asset delete` subcommand with `--yes` / `--json` flags. Requires
    `--yes` when stdin is not a TTY.
  - `backend/tools/tests/test_core.py`: `DeleteTest` (delete removes asset + all versions; unknown asset
    and escaping ids raise `AssetNotFound`). Full suite 101 tests: 100 pass, 1 pre-existing environmental
    failure (`RealCharacterRigTest` needs `/tmp/char_in.glb`), unrelated.
  - `app/api/assets/[id]/delete/route.ts`: `DELETE` handler wrapping `asset delete --yes`.
  - `app/assets/[id]/page.tsx`: destructive “Delete asset” button in the header (confirmation dialog, then redirect to the library).
  - `components/studio/asset-card.tsx`: hover “Delete” button on every asset card (confirmation dialog).
  - Typecheck (`tsc --noEmit`) exit 0; ESLint on all three files: no issues.

## Session 13 (2026-12-19): ComfyUI security hardening

- **ComfyUI hardening** (SECURITY.md §5, KNOWN_ISSUES #14 follow-up): `_enforce_hardening()` was a stub
  that recorded policy but did not enforce it. It now:
  - Loads pinned ComfyUI workflow templates from `backend/tools/core/workflows/` (only shipped
    templates may be used; user-supplied workflows are rejected)
  - Rejects any node whose `class_type` is not a ComfyUI built-in or a pinned custom node in
    `ALLOWED_CUSTOM_NODES` for that workflow
  - Rejects model inputs (ckpt_name, vae_name, control_net_name, …) that do not end in
    `.safetensors` or `.gguf` (no pickles)
  - `run()` now substitutes the prompt/seed into the template, POSTs the full workflow to
    `/prompt`, polls `/history/<id>` for completion, and downloads the output image
  - New pinned workflow template: `backend/tools/core/workflows/default.json` (text→image)
- `backend/tools/tests/test_comfyui.py`: 17 unit tests — hardening pass/reject cases, workflow
  loading/substitution, detect reachable/unreachable. All pass with mocked urllib (no ComfyUI
  server needed).
- Verification: Python suite 118 tests, 117 pass (1 pre-existing environmental failure unrelated);
  typecheck pass; lint 0 errors; vitest 27/27; next build OK.

## Session 14 (2026-12-20): contract and security tests

- **Provider contract tests** (`backend/tools/tests/test_provider_contract.py`, 15 tests): every
  registered provider has a kebab-case unique id, valid kind, non-empty name/homepage, valid
  capability fields, valid licence records (commercial-clear needs source_url + verified_on),
  `detect()` < 2 s and deterministic, and `assess()` never reports SUITABLE for a provider that is
  not installed (remote providers are EXTERNAL).
- **Pipeline engine tests** (`backend/tools/tests/test_pipeline.py`, 21 tests): DAG validation
  (duplicate ids, missing capability/builtin, forward input refs), `plan()` provider resolution,
  assessment recording, optional not-installed skip, `--allow-remote` for remote providers,
  `run()` stage execution, output checksums + parent links, completed-stage skip on resume,
  optional failure continues / non-optional failure fails, not-installed fails, builtin stages,
  level progression, retries vs idempotent=false.
- **Provenance tests** (`backend/tools/tests/test_assets.py`, 7 tests): artifact checksums recorded
  and re-verifiable, parent links across stages, licence combination worst-of, unknown stays
  unknown, version parent links on revise.
- **Security tests**: `backend/tools/tests/test_security.py` (5 tests — `APOLLO_PLUGINS` only loads
  listed `module:Class` plugins, broken/malformed plugins skipped without crashing) and
  `tests/security.test.ts` (9 vitest cases — `resolveReadable` rejects NUL/empty, `..` traversal,
  absolute paths; allows docs, tools/manifests, unreal screenshots, source-assets; rejects files
  outside allowed roots).
- Verification: Python suite 166 tests, 165 pass (1 pre-existing environmental failure unrelated);
  typecheck pass; lint 0 errors; vitest 36/36; next build OK.
- Fixed `components/job-view.tsx`: `projectFromUrl()` now guards `window` access
  (`typeof window === "undefined"`) so `/jobs/[id]` server-renders instead of crashing with
  `window is not defined` and falling back to client-only rendering.

## Session 15 (2026-12-20): asset card rework

- **Asset card** (`components/studio/asset-card.tsx`): reworked on the shadcn/ui `Card` primitives
  (dropped `Card` itself, kept `CardHeader`/`CardContent`/`CardAction`):
  - Top action bar above the thumbnail holds the select checkbox (when `onSelect` given) and the
    hover-revealed Delete trash can; both appear on hover and stop click propagation so they
    don't navigate to the asset page.
  - Card owns its own shadcn `Dialog` confirmation (“Delete …? This cannot be undone…”), so the
    trash works consistently on both `/assets` (grid) and `/` (home). `onDelete` callback tells
    the parent to remove the card from its list after a successful DELETE (`app/page.tsx` reloads
    the assets poll so recent-asset cards disappear from `/`).
  - Thumbnail renders full-bleed with a status overlay chip (`running`, `failed`, `cancelled`,
    `interrupted`) only when the version is in a meaningful non-completed state; GLB size badge
    shown only when the main artifact is a GLB.
  - Live status repeated inline under the asset name alongside the level/licence/category chips.
  - “Open GLB” button under processed GLB assets, opening the served GLB in a new tab.
  - `npm run typecheck` exit 0; `npm run lint` 0 errors on the file; `npx vitest run` 36/36;
    `next build` 0 errors.

## Blockers / approvals needed

- trellis.cpp weights (≈ 16.5 GB): owner's approval before download.
- Milestone E remaining pieces (no downloads needed; pick with the owner): first-run setup wizard, regression set and benchmarks, CI already done (KNOWN_ISSUES #13). Resource scheduling done (this session).
- **ACE-Step is NOT installed**: no `ace-step` binary, no pipx venv, no Python package. D3 audio's
  ffmpeg/ffmpeg-audio part and D4 2D (Pillow) are verified end to end with real tools (ffmpeg on PATH,
  Pillow 13.0.0) — `test_d34.py` 5 tests pass. The `audio.generate.music` ACE-Step part still needs the
  download + owner approval; no downloads happen from Apollo.

## Verified this session (session 8, 2026-12-19)

- D3 `ffmpeg-audio`: fixed loudness/true-peak parser (was matching neither ffmpeg's summary `I:` line
  nor its `Peak:` block → `_passes` always True); verified against real ffmpeg output. `test_d34.py`
  FfmpegAudioTest (detect + process) passes.
- D4 `2d`: atlas pack (`image.pack.atlas`) + 2D checks (`image.check.2d`), incl. failing block-size
  case; `test_d34.py` TwoDTest (detect, pack, check pass/fail) passes.
- Full Python suite: 80 tests, 79 pass; the single failure is pre-existing environmental
  (`RealCharacterRigTest` needs `/tmp/char_in.glb`), unrelated.
- D6 Unreal import check wired into pipelines (typecheck pass, lint exit 0, vitest 21/21): `engine=unreal`
  runs `unreal-import` then `_unreal_verdict` in `prop-3d`, `prop-3d-from-brief` and `character-3d`;
  `test_unreal_import_validation` and `test_unreal_engine_stage_runs_with_fake_provider` pass.

## Install from the UI (session 6)

Providers that are missing now show an **Install provider** button on `/providers`. Clicking it starts
a `python -m tools provider install <id>` job (live log on its job page), implemented as:
- `Provider.install_hint` + a default `Provider.install()` on the base class that raises
  `NotImplementedError` unless a subclass overrides it.
- `TextArtCompiler.install(log)` runs `pipx install <program>` for KILN/PAGAN/SEGAN.
- CLI: `python -m tools provider install <id> --json`.
- API: `POST /api/studio/providers/[id]/install` starts the job and returns its id.
- UI: `app/providers/page.tsx` renders the button only on not-installed cards and refreshes
  the provider list when done.

- PAGAN real-build test CLI: `python -m unittest tools.tests.test_textart -v` (PaganBuildTest runs
  only if `pagan-gen` is on PATH; SeganBuildTest only if `segan-gen` is).
- D5 run CLI: `python -m tools asset run <id> --pipeline character-3d --param path=<mesh.glb>
  [--param target_height_m=1.8 --param max_triangles=5000]`.
- Plan first: `python -m tools pipeline plan character-3d --param path=<mesh.glb> --json`.
## Session 17 (2026-12-20): preview.png blank bug fixed

- **Known issue: `preview.png` was always blank.** `BlenderThumbnail` (`backend/tools/core/blender.py`,
  stage `preview` in `prop-3d` / `character-3d`) wrote a valid but fully transparent 512x512 PNG (alpha 0
  everywhere, ~57 KB) and still reported success, so the fix is easy to miss.
- **Root cause:** `preview_thumbnail.py` set the camera rotation to `(cam_obj.location - center)` while the
  camera looks down its **-Z** axis; -Z then pointed *away* from the mesh, so the camera framed empty space.
- **Fix:** `(center - cam_obj.location)` (look from camera toward the mesh) in
  `backend/tools/core/blender_scripts/preview_thumbnail.py:34`.
- **Regression test:** `tools.tests.test_core.RealPreviewThumbnailTest.test_preview_has_visible_pixels`
  runs a real `prop-3d` crate and asserts the preview PNG has >5% visible (alpha>0) pixels and some
  fully opaque ones. Fails with the inverted camera (0.0% visible), passes with the fix (~20% visible).
  Verified: new test fails on the buggy script and passes after the fix; full suite has 2 pre-existing,
  unrelated failures (missing `/tmp/char_in.glb` rig test; `test_only_listed_plugins_are_loaded` plugin
  class-identity under the `-t .` discovery prefix). `npm run typecheck` passes.

## Useful facts

- Reference machine: Apple M1 Pro, 16 GB, macOS 27.3, Python 3.15.3, Node 26.14.
- Godot 4.7.2 exits 0 on failed imports: check logs and files.
- Asset library: `APOLLO_LIBRARY`, else `<source_assets>/library` (`~/apollo/source-assets/library`). Use a scratch
  `APOLLO_LIBRARY` for tests so nothing lands in the game's folder.
- Packages are installed with pnpm (`node_modules/.pnpm`); `package-lock.json` is kept in step with
  `npm install --package-lock-only --legacy-peer-deps` (npm refuses otherwise because of #17's peer conflict).
- Turbopack dev can keep a stale server module after an edit changes a function's signature: restart the dev server.
- Browser verification (see `docs/DEVELOPMENT.md` §6b): `await browser.open({name, url: "http://127.0.0.1:4851/<page>", headed: true, viewport: {width:1280, height:800}})`, then `tab.waitForUrl`, `tab.waitForText`, `tab.screenshot({fullPage:true})`, `read(shot + "?q=<question>")`, `tab.close`. Dev server runs on `PORT` (default 4851); a stale `next dev` may be on another port — check `.next/dev/logs/next-development.log` or `curl`.
- Disclosure report CLI: `python -m tools asset disclosure <id> [--version v0001] --to <dir>
  [--format both|json|md] [--json]`; wraps a single-asset report into library shape for Markdown.
- D1 run CLI: `python -m tools asset run <id> --pipeline prop-3d-from-brief --param brief="..." 
  [--param seed=1 --param image_width=512 --param image_height=512 --param image_steps=4]`.
  Plan first: `python -m tools pipeline plan prop-3d-from-brief --param brief="..." --json`.

## Session run-log template (RUNLOG-style)

Modelled on `tiagozaccaro/local-ai-agent-team-game` RUNLOG.md: every session appends a block with
wall time, session steps by tool, subagent calls, context tokens, files changed, QA evidence, and a
Totals table across sessions. Copy this block for each session:

```
## Session N (YYYY-MM-DD): one-line summary

| Metric | Value |
|---|---|
| Wall time (min) | N |
| Main-session steps | N; edit N, bash N, task N, read N |
| Subagent calls | N (name xN, name xN, ...) |
| Context at end (main session) | N tokens |
| Output / reasoning tokens (main session) | N / N |
| Result | N files changed, +N / -N; commit <sha> |

- **What landed:** ...
- **QA evidence:** ... (e.g. `python -m tools qa run ...` exit 0, `benchmark --concurrency N`,
  `pytest`/`vitest`/`tsc`/lint results)
- **Media:** ... (screenshots, clips, GLBs)

## Totals

| | R1 | R2 | ... | RN | Total |
|---|---|---|---|---|---|
| Wall time (min) | N | N | ... | N | ~N |
| Main-session steps | N | N | ... | N | N |
| Subagent calls | N | N | ... | N | N |
| Context at end | N tokens | N tokens | ... | N tokens | peak N tokens |
| Lines changed | +N/-N | +N/-N | ... | +N/-N | ~N added |
```

Keep each block under ~60 lines; link to full evidence under `qa/out/<label>/report.json` and
`benchmark_baseline.json` rather than pasting raw numbers here.
