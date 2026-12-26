# Changelog

## Unreleased: the rest of blender-kiln

### Added
- Skills for any agent (create, change, review, finish an asset), read with `list_skills` and
  `read_skill`.
- A new model from a script a person approves (`create-3d`). Changes now work on rigged characters.
- Poly Haven CC0 textures and models, downloaded only after the script is approved.
- Checks on a version: renders, UVs, printing, comparison with a reference picture.
- Downloads: GLB, FBX, USDZ, STL, 3MF, a flattened STL, a printer fit test, LODs and a compressed web copy.
- Colour finishes with a switcher in the viewer, duplicates, photo projection.
- Screenshots on notes, and models already in the project folder can become assets.
- Assistant tools for all of the above; over MCP, pictures and the reason for a refusal come back.

- A script that does not parse is refused when it is submitted, and the approval card names what
  will be downloaded.

### Changed
- MCP: a chat's own agent and full-control tokens may use tools that only queue work for a person
  or write inside the library. Where a tool and a REST route share a name, the tool is given.

## Unreleased: feedback for change scripts

### Fixed
- A failed change script reports its own Python error, not only Blender's exit code.
- `list_notes` gives `last_error`, and `change_model` tells the agent why it was refused.
- The agent is told not to look objects up by name, and where the axis and origin are.

## Unreleased: the change loop

### Added
- Notes on an asset: write what is wrong and pin it on the model; replies, done, dropped, reopen.
- `change-3d`: a Blender script changes a prop as a new version. A person reads and approves the
  script first; an MCP token and the command runner cannot.
- "Before and after" on a changed note.
- Assistant tools `list_notes`, `reply_to_note` and `change_model`; `asset note` on the command line.

### Security
- An approved change script runs in Blender with the rights of Apollo's account. Nothing contains it.

## Unreleased: asset workspace

### Added
- The asset page is a workspace: versions, a large viewer, and decisions and stages beside it.
- Viewer: shading modes, wireframe, grid, size and triangles, bones, set views, play and pause.
- Compare two versions on one camera, with a divider or side by side.

### Fixed
- Draco and meshopt compressed models open.

## Unreleased: project folders and publishing

### Added
- A project is a folder: open it from the header. Every version is kept in `<folder>/apollo/`.
- **Publish** on an asset puts its package in `<folder>/assets/<type>/<name>/`, or another folder
  chosen in Settings → Projects. Only files Apollo wrote and nobody changed are replaced.
- Each browser tab has its own project. Another library's assets can be copied into a project.

### Changed
- `PUT /api/studio/projects/{name}` is replaced by `POST /api/studio/projects/open`.
- "Copy package" left the Export tab; `asset export` still does it from the command line.

## Unreleased: the rest of the AssetFurnace features

### Added
- "Reduce by" (`cleanup`): rebuild a model with baked textures on purpose, or as quads (QuadriFlow).
- Lower levels of detail get their own textures, with the relief they lost in a normal map
  (`lod_bake`, on by default; levels made before looked different).
- Compressed `.web.glb` copies with gltfpack (`web_copy`; install gltfpack from Models
  & tools).
- "Move joints" on a rigged character: shift joints, and the motions play again as a new version
  (`joint_version`, `joints`). The mesh and skin weights are unchanged.
- FLUX.2 Klein through stable-diffusion.cpp, for drawing pictures without MLX (Windows, Linux).
  **Never run with its weights.**
- Stable Fast 3D as an image-to-3D model (`provider.source=sf3d`, Apple Silicon), off until you agree
  to Stability's licence. **Never run by Apollo**: the weights are gated and were not downloaded.
- Qwen-Image 2.1 as a second picture model (`picture_model=qwen`), off until you approve its licence
  warning. **Never run with its weights.**
- Hunyuan3D 2.1 on Linux with an NVIDIA or AMD card, and Stable Fast 3D on AMD. **Never built or run:
  no such machine here.**
- Add-ons: tools from someone else's repository, pinned to a commit, installed on Models
  & tools after you read the plan, and used from a 3D prop (`source=addon`).
- The Blender helper scripts, listed by `python -m tools blender-helpers` and `GET /blender-helpers`.

### Changed
- A licence that limits use (territory, non-commercial) no longer blocks a model. It shows a warning,
  and the model runs once the Apollo user approves it. Output keeps its classification.

### Security
- Approving a licence or installing an add-on is a person's step: neither is an MCP tool, and the
  command runner (which agents can use) now refuses both.

### Removed
- The AssetFurnace card under the Apps tab, and a check of AssetFurnace's provenance files that
  nothing called.

## Unreleased: Models & tools page

### Changed
- "Providers" is now **Models & tools** at `/tools/` (`/providers/` forwards there), with the tabs
  Engines, Downloads and Apps.
- Apps lists only what you start or open: Kiln Studio, Unreal Editor and NgenSprite.
  Blender, FLUX.2 klein, ACE-Step, KILN, PAGAN and SEGAN were repeats of entries under Engines.

## Unreleased: rights of imported files

### Fixed
- An imported file declared `not-applicable` showed as "Yours". It is now recorded as
  "Conditions: declared by the user, not verified", like `commercial-clear`.
- The licence note can be written on every form that asks for a licence, and is kept for pictures.

### Removed
- "Concept image's licence" on "3D prop from brief", which was never read.

## Unreleased: interrupted runs

### Added
- An asset run cut off by a reboot, crash or kill is queued again and continues from its last
  finished stage. Once only, and never a run allowed to use a remote provider.

### Fixed
- After a reboot, a run whose process id was reused showed as running for ever and held the queue.
- A leftover version lock whose process id was reused no longer stops a resume.

## Unreleased: pipeline interpreter

### Fixed
- The pipeline runs with the server's own Python, not the first `python3` on `PATH`, which on
  macOS can be 3.9 and made Assets and Reviews fail.
- The server log says why a studio request was refused.

## Unreleased: progress of pipeline runs

### Added
- A running pipeline shows the stage it is on, the engine's or sampler's step, and about how long is
  left, from how long the same stages took before. Both the Runs list and the run page show it.

### Fixed
- Pipeline runs showed no progress at all, and the run page had no progress bar.

## Unreleased: website fixes, 2026-12-26

### Fixed
- The site's placeholder screenshots are real captures, and its social preview image exists.
- The docs page no longer scrolls sideways on a phone.

## Unreleased: music and sound effects

### Added
- `music` pipeline: from a description (ACE-Step 1.5, local) or a file; trimmed, looped on whole
  bars, set to a loudness, exported as WAV and OGG.
- `sfx` pipeline: a built-in synthesiser (nine kinds of interface and retro sounds, no download) or a
  file; trimmed, levelled, exported.
- Sound effects from a description with MOSS-SoundEffect v2.0 (Apple Silicon; about 6.9 GB from
  Models and dependencies). Slow on a 16 GB M1 Pro: 14 minutes a sound at 100 steps.
- ACE-Step 1.5 on Models and dependencies (pinned source and weights, about 11.5 GB).
- The asset page plays sounds, and repeats a music loop without the browser's gap.
- MP3 and FLAC can be imported.

### Changed
- `ace-step` now runs ACE-Step's own Python; the old provider called a program ACE-Step does not have.
- `ffmpeg-audio` now edits the audio (it only measured and copied).

## Unreleased: full control over MCP, 2026-12-25

### Added
- An MCP token can be given full control (Settings, MCP). Its agent gets one tool per REST route,
  so it can do what its owner can in the web app, without being asked: run pipelines, decide review
  gates, delete assets, manage users, accept component licences and use remote services. Signing in,
  passwords and MCP tokens are left out. Calls that change something are in the audit log as
  `mcp.call`. Existing tokens stay read-only.

## Unreleased: feature parity with AssetFurnace, phase 5

### Added
- 2D images and sprites (`sprite-2d`): smooth or pixel art, from a description or a picture;
  background removal, sheet splitting, atlas, SVG. Pixel art recovers the painted grid, or a model
  (XPixel LoRA) redraws the picture on an exact one. Optional parts for animation: make the whole
  picture, then each marked part is drawn again whole (hidden areas included), placed back on it and
  adjustable by hand, exported with pivots. SAM 2.1 and XPixel install from Models and dependencies.
- "Models and dependencies" (Providers page, and `python -m tools component list|install|remove`):
  what is installed, what each download costs, its source and licence; install after you agree, with
  pinned revisions and a free-space check; remove the model sets Apollo itself downloaded. Programs
  on the system (Blender, Godot, FFmpeg, Git, CMake) are only reported.
- Models and dependencies now installs Blender, Godot, FFmpeg, Git, CMake and uv (with Homebrew or
  winget, showing the command first), creates the AI Python environment, and fetches blender-kiln at
  a pinned commit. A package manager itself is never installed, and Linux without Homebrew gets the
  command to run by hand.
- Neck cut for hero faces: set the cut height as a percentage of the model's height (`neck_cut`, or
  "Neck cut" on the asset page), and redo only the join from an earlier version (`graft_version`).
- Hero face (`hero_face=yes` in `character-3d` from a picture): the head is cropped, upscaled with
  Real-ESRGAN, built on its own and grafted onto the body. The weights and the two new packages
  (`trimesh`, `rtree`) install from Models and dependencies. The collar join
  can be ragged (seen on the one real run).
- Four-legged characters: `character-3d` with `body=quadruped` rigs a standing animal with
  SkinTokens and plays scripted idle and walk cycles (blender-kiln's). `facing` turns a model or
  picture seen side-on to face forward.
- Hunyuan3D 2.0 as another image-to-3D model (`provider.source=hunyuan3d`, Apple Silicon), off by
  default: its licence excludes the EU, the UK and South Korea. It turns on only after you agree and
  name your country (Models and dependencies, or `component accept`); output is marked
  territory-restricted. **It has never been run by Apollo**: the model was not downloaded.
- Roblox export (the asset page's Export tab, and `asset roblox <id> --to <folder>`): a copy of a
  packaged version sized in studs, with PNG maps, a check against Roblox's limits, import steps and
  LICENSES.md. Too many triangles is reported, not fixed. Animations are left out. Not yet imported
  into Roblox Studio from Apollo.

### Changed
- `trellis-cpp` is now TRELLIS.2 run through the Pixal3D engine (`provider.source=trellis-cpp`; weights
  with `python -m tools.core.pixal3d_setup --trellis`, 6.9 GB). The old provider asked a local server
  for requests the engine's server does not accept. One real run on an M1 Pro 16 GB took 637 s; its
  colours came out darker than the picture. No back views, Pixel Match or skins with TRELLIS.2.

## Unreleased: feature parity with AssetFurnace, phase 4

### Added
- Pixel Match: a model made from a picture is painted with the picture's own pixels where the
  picture can see it (`pixel_match`, on by default).
- Front and back: `prop-3d` and `character-3d` can build from two pictures, with your own back view
  (`back_image`) or one drawn by FLUX.2 Klein (`back_view=draw`). Needs
  `python -m tools.core.pixal3d_setup --multiview`.
- Four views: add a right side (`right_image`, or `side_view=draw`); the left side is its mirror
  unless you give `left_image`. The sides shape the model and are not painted from.
- Spot fix: on a prop or character version, mark places on the model ("Fix a spot") and repaint them
  from the picture, fill a hole or smooth bumps. The result is a new version (`fix_version`, `spots`).
- Picture brush: paint over part of the front or back picture, say what belongs there, and only that
  part is redrawn (`brushes`). The run waits for approval before it builds a model from it.
- Skins: new paint on a finished character or prop with the same shape ("New skin", `skin_version`,
  `skin`). You approve each repainted picture; the new paint is baked onto the old UVs, so the mesh,
  rig and motions are unchanged. Works on models made after this change from one or two pictures;
  run `python -m tools.core.pixal3d_setup` again to rebuild the engine.
- Processing records where it moved the mesh (`placement` in its report).

### Fixed
- A model built from several views now records which weights made it under a licence entry that
  names the multi-view set.

## Unreleased: feature parity with AssetFurnace, phase 3

### Added
- `character-3d` can start from a picture, rig with SkinTokens (`provider.rig=skintokens`), play
  preset motions (`motions`), and give bones Unity Humanoid names (`bone_names=unity`). The
  rigger and clips come from the blender-kiln plugin.
- The 3D viewer lists a model's animations.

## Unreleased: feature parity with AssetFurnace, phase 1

### Added
- Levels of detail: `prop-3d` can package up to three lighter copies (`lods` 1 to 3).
- Prop sheets: `prop-sheet-3d` splits one mesh holding several props, stands each up, cleans,
  validates and packages them, with two levels of detail each. No engine import check yet.
- Textures can be re-encoded as WebP (`texture_format=webp`).

### Fixed
- BiRefNet was counted as generative AI in the Steam disclosure.
- Processing a model whose mesh sits under a moved or turned parent node lost that transform,
  leaving the model off centre or facing the wrong way.

### Changed
- Picture-to-3D runs Pixal3D directly (provider `pixal3d`); AssetFurnace is no longer needed.
  Set the engine up with `python -m tools.core.pixal3d_setup`. Saved plans that name
  `assetfurnace-pixal3d` use the new provider.
- A picture given to `prop-3d` has its background removed by BiRefNet first, when installed.
  A picture that is already cut out is kept as it is.

## Unreleased: full test pass of the Studio, 2026-12-25

### Fixed
- Rejecting a gate ends the version (`rejected`); it used to stay "awaiting approval".
- Only a gate that is waiting can be decided; any stage name was accepted before.
- Reviews lists waiting gates of every version, not only the latest.
- A version paused at a gate shows its level and licence instead of "Draft, rights unknown".
- Resuming past a gate works for a run that had opted in to a remote service.
- `prop-3d-from-brief` and `character-3d` no longer override the asset's engine with Godot.
- Unknown assets, bad numbers, missing files and failed installs answer with a message, not a
  Python traceback. A blank asset name is refused.
- Stopping a run just as it starts now stops it.
- Image-to-3D models no longer come out crumpled. A heavy mesh with edges shared by three or
  more faces is rebuilt as a closed surface, reduced, and re-textured from the original
  (`blender_scripts/rebuild.py`). This also gets it within the triangle budget.
- Importing a GLB failed at the engine check and packaging.
- Scaled meshes that did not already stand on the ground were placed off it.
- Preview thumbnails were very dark and the model small in the frame.
- Models made from a picture no longer lean with the camera's angle: processing stands them
  upright (`blender_scripts/upright.py`). New "Stand it upright" field: auto, yes or no.

### Changed
- Approving the last waiting gate continues the run; no separate Resume press.
- Install is offered only for providers Apollo can install (KILN, PAGAN, SEGAN, Pillow); the
  others show how to install them.

## Unreleased: moved onto prometheus-shadcn, 2026-12-25

### Changed
- The web app is rebuilt on the prometheus-shadcn template: a static Next.js app served by FastAPI, with
  accounts, audit log, assistant, MCP, automation and updates. Apollo is its `studio` feature.
- The pipeline moved from `backend/` to `packages/pipeline/` (same `python -m tools`).
- Agents are the template's chat with external agents (ACP), working in the game repository.
- Projects are saved on the server, each with its own repository and library folder.

### Removed
- Apollo's own agent threads: roles, side-by-side compare, branching and export, and `studio show/ask`.
  `python -m tools studio` is gone; old threads and jobs are not imported.
- `STUDIO_TOKEN`/`STUDIO_HOSTS` remote login (use accounts), and routes no page used (decisions,
  register, manifests, recent, find).

### Added
- Apache-2.0 licence.
- Assistant and MCP tools for the library, pipelines, providers and runs.
- Steam AI-content disclosure from the Export tab; allow-remote switch on a run.

### Fixed
- Approving from the Reviews page: `asset approvals --all` gave no version.
- Bulk and list-view delete only hid assets; they now delete.
- A queued heavy run now starts for every project, not just the default one.

## Unreleased: session 17, 2026-12-20

### Fixed
- **`preview.png` was always blank.** The thumbnail render (`preview_thumbnail.py`) aimed the camera away
  from the mesh, producing a fully transparent 512x512 PNG that still reported success. Now aims from the
  camera toward the mesh; `test_core.RealPreviewThumbnailTest` guards the regression (asserts visible
  pixels, catches the inverted camera).
- `lib/server/paths.ts`: `resolveReadable` now allows reading the bare `source-assets` folder itself
  (previously only `source-assets/<path>` matched), so clicking the top-level source-assets folder in the
  Library returns its contents instead of a 403 “Not readable”. Added a vitest case in
  `tests/security.test.ts`.


### Added
- Agents screen now matches the rest of the Studio: normal header, project-scoped URLs, and a
  standalone compose form instead of cramming it into the page header.
  - `app/agents/page.tsx`: rewritten to use `useProjectUrl()` for `?project=` scoping; header
    description shows conversation count; Collapse/Compose toggle for `AgentComposer` moved out of
    `PageHeader` into its own section; thread cards show a runner chip (Claude Code / OpenCode /
    omp / Hermes), turn count and started time; delete dialog wired to `DELETE /api/threads/<id>`;
    unused imports removed.
  - `app/agents/[id]/page.tsx`: summary strip under the header (agent, role, mode, turns, started
    time; compare-group row when part of a side-by-side comparison).
  - `components/agent-composer.tsx`: accepts a `className` prop so the list page can hide it.

### Added — approval gates & multi-engine pipeline
- `backend/tools/core/engines.py`: `Engine` dataclass (Godot / Unreal / Unity / generic), lazy registry `get()`,
  and `engine_tail_stages()` building import check → verdict → package for any registered engine.
- `backend/tools/core/providers/unity.py`: `unity-import` provider (`engine.import-check.unity`) — Unity Editor
  is never downloaded; reports `not-installed` until `APOLLO_UNITY` points at the editor binary.
- `backend/tools/core/validation.py`: `validate_unity_import` profile registered in `PROFILES`.
- `backend/tools/core/pipeline.py`: dependency-aware skipping — when an input-producing stage is skipped
  (engine not installed), dependent optional stages (engine-check) are skipped too instead of failing.
- `backend/tools/core/approvals.py`: approval gate state machine (`pending` / `approved` / `rejected`),
  `set_approval`, `approval_state`, `pending_approvals`; decisions recorded under `approvals` in
  `version.json`.
- `backend/tools/core/pipeline.py`: stages pause at unapproved approval gates with status
  `awaiting-approval` (exit 0, not a failure); `asset resume` continues once every pending gate is
  decided; `plan()` reports each gate's state to callers.
- `backend/tools/core/pipelines.py`: `prop-3d` and `character-3d` use `engines.engine_tail_stages`;
  `validate` has `approval="after"`, `package` has `approval="before"`; from-brief `source` has
  `approval="after"`.
- `backend/tools/core/cli.py`: `asset approve <id> <version> <stage> --approve|--reject [--note] [--json]`
  and `asset approvals [--asset <id>|--all] [--version] [--json]`; awaiting-approval counts as completed.
- `backend/tools/core/assets.py`: `Library.pending_approvals()`.
- Frontend: `lib/studio-types.ts` gains `Approval` type plus `approval`/`approval_state` on
  `StageState`/`PlanRow` and `awaiting-approval`/`rejected` on `VersionStatus`; new API routes
  `POST /api/assets/[id]/approve` and `GET /api/approvals`; new `Approvals` page
  (`app/approvals/`), `ApprovalRow` component (`components/studio/approvals.tsx`), approval chips and
  decide buttons wired into the asset page stage timeline, and an "Approvals" entry in the sidebar.

## Unreleased: session 14, 2026-12-20

### Added
- Contract and security tests:
  - `backend/tools/tests/test_provider_contract.py`: 15 provider contract tests (kebab-case unique
    ids, valid kinds, capability fields, licence records, `detect()` < 2 s and deterministic,
    `assess()` consistent with install state).
  - `backend/tools/tests/test_pipeline.py`: 21 pipeline engine tests (DAG validation, plan()
    provider resolution and assessment, optional-skip, `--allow-remote`, run execution, output
    checksums and parent links, resume-skip, retries vs idempotent=false, builtin stages, levels).
  - `backend/tools/tests/test_assets.py`: 7 provenance tests (checksums re-verifiable, parent links,
    licence worst-of combination, unknown stays unknown, version parent links on revise).
  - `backend/tools/tests/test_security.py`: 5 plugin-loading tests (`APOLLO_PLUGINS` only loads
    listed `module:Class` plugins; broken/malformed plugins skipped without crashing).
  - `tests/security.test.ts`: 9 vitest cases for `resolveReadable` path confinement (rejects NUL/
    empty, `..` traversal, absolute paths; allows docs, tools/manifests, unreal screenshots,
    source-assets; rejects files outside allowed roots).

### Fixed
- `lib/server/paths.ts`: `resolveReadable` now allows reading the bare `source-assets` folder
  itself (previously only `source-assets/<path>` matched), so clicking the top-level source-assets
  folder in the Library returns its contents instead of a 403 “Not readable”. Added a vitest case
  in `tests/security.test.ts`.
- `components/job-view.tsx`: `projectFromUrl()` guarded `window` access (`typeof window ===
  "undefined"`) so the job page server-renders instead of crashing with `window is not defined`
  and falling back to client-only rendering.

### Changed
- `components/studio/asset-card.tsx`: asset card reworked on the shadcn/ui `Card` primitives —
  top action bar with hover-revealed select checkbox (when bulk-selecting) and Delete trash can;
  card owns its own shadcn `Dialog` confirmation (“Delete …? This cannot be undone…”) so the
  trash works on both `/assets` (grid) and `/` (home); image status overlay chip on the
  thumbnail (running/failed/cancelled/interrupted); size badge shown only for GLBs; live status
  repeated inline under the asset name; “Open GLB” button under processed GLB assets.

## Unreleased: session 13, 2026-12-19

### Added
- ComfyUI security hardening (SECURITY.md §5):
  - `backend/tools/core/providers/comfyui.py`: `_enforce_hardening()` now actually enforces the
    policy — loads pinned workflow templates from `backend/tools/core/workflows/`, rejects any
    node whose `class_type` is not a ComfyUI built-in or a pinned custom node for that workflow,
    and rejects model inputs that do not end in `.safetensors` or `.gguf` (no pickles).
  - `run()` substitutes the prompt/seed into the template, POSTs the full workflow to ComfyUI's
    `/prompt`, polls `/history/<id>` for completion, and downloads the output image.
  - `backend/tools/core/workflows/default.json`: pinned text→image workflow template.
  - `backend/tools/tests/test_comfyui.py`: 17 unit tests for hardening, workflow loading,
    substitution, and detect (all pass with mocked urllib; no ComfyUI server needed).

## Unreleased: session 12, 2026-12-19

### Added
- Asset deletion everywhere — CLI and UI:
  - `asset delete <id> [--yes]` removes an asset directory and every version and artifact
  from the library (permanent; exports copied to a game repo are untouched). Requires `--yes` when stdin
  is not a TTY.
  - `backend/tools/core/assets.py`: `Library.delete(asset_id)` validates the id (rejects path escape),
    raises `AssetNotFound` when missing, then `shutil.rmtree`s the asset directory.
  - `backend/tools/core/cli.py`: `asset delete` subcommand with `--yes` / `--json` flags.
  - `backend/tools/tests/test_core.py`: `DeleteTest` (delete removes asset + all versions; unknown asset
    and escaping ids raise `AssetNotFound`). Full suite 101 tests: 100 pass, 1 pre-existing environmental
    failure (`RealCharacterRigTest` needs `/tmp/char_in.glb`), unrelated.
  - `app/api/assets/[id]/delete/route.ts`: `DELETE` handler wrapping `asset delete --yes`.
  - `app/assets/[id]/page.tsx`: destructive “Delete asset” button in the header (confirmation dialog, then redirect to the library).
  - `components/studio/asset-card.tsx`: hover “Delete” button on every asset card (confirmation dialog).

## Unreleased: Milestone E — first-run setup wizard

### Added
- Setup wizard at `/setup` (first-run): scans the machine via `/api/setup/scan` (hardware + provider readiness),
  validates a game-repository root via `/api/setup/validate` (must exist and be a directory), creates the project
  via `/api/projects`, then reports "Set up complete" and links to the assets library.
  - `app/api/setup/scan/route.ts` and `app/api/setup/validate/route.ts`: new setup API routes.
  - `lib/setup.ts`: pure `validateRepoRoot` (exists + is directory, `~` expansion), unit-tested in `tests/setup.test.ts`.
  - `app/setup/page.tsx`: scan → repository → review → done wizard UI.
  - `components/app-sidebar.tsx`: Setup entry added to the Setup group.
  - `tests/setup.test.ts`: 6 vitest cases for `validateRepoRoot`.

- Regression set: `backend/tools/tests/test_regression.py` — 2 pinned prop-3d runs (crate, barrel, procedural source, real Blender 5.3 + Godot 4.7.2) asserting completed / exported / validation-pass / manifest sha, with a per-run timing baseline in `test_regression.baseline.json` (2× baseline flags a regression). Skipped when Blender/Godot absent.
- Benchmark command: `python -m tools benchmark run <pipeline>` runs a pipeline once in a temp library and records wall time + peak child RSS, appended to `benchmark_baseline.json`. Measured runs (crate, barrel prop-3d) added to `docs/RESEARCH/HARDWARE.md` §4.
- Upgrade guidance: `python -m tools upgrade check` compares installed tool versions against `docs/DEVELOPMENT.md` §1 minimums.
- Install contract: `trellis-cpp`, `ace-step`, `comfyui`, `meshy` expose `install_hint` + `install()`. `trellis-cpp`/`ace-step`/`comfyui` refuse to download (user installs externally); `meshy` is online-only — nothing to install locally, just set `MESHY_API_KEY` and opt in per run.

- Asset page gains a **Compare** tab: `VersionCompare` component (`components/studio/version-compare.tsx`) shows any two processed versions of an asset side by side, each with its GLB viewer, file size and stage/provider line, driven by two version pickers. Tab is fetched on demand (full version records via `/api/assets/<id>/versions/<version>`).
  - `app/assets/[id]/page.tsx`: `Compare` tab wired into the existing Tabs; controlled tab state; version records loaded on first open of the compare tab.
- Jobs list page (`app/jobs/page.tsx`) now shows each queued heavy job's place in line ("number N in line"), matching the header's running/waiting count. Heavy work still runs one job at a time.
  - `lib/server/jobs.ts`: `listJobs` computes `queuePosition` for queued heavy jobs (oldest first); `runQueuedNow` and `cancelJob` already act on queued jobs.

## Unreleased: session 8, 2026-12-19

### Added
- D6 `engine.import-check.unreal` wired into pipelines: `prop-3d`, `prop-3d-from-brief` and
  `character-3d` now run `unreal-import` then `_unreal_verdict` when `engine=unreal`, so an
  exported package is marked engine-verified for Unreal too (`unreal-editor` is never started or
  downloaded — reports `not-installed` until `APOLLO_UNREAL` points at it).
  - `backend/tools/core/validation.py`: `validate_unreal_import` profile added to `PROFILES`.
  - `backend/tools/core/pipelines.py`: `_unreal_verdict` builtin; `engine == "unreal"` branch in
    `_prop3d_tail_stages` and `_character_3d_stages`.
  - `backend/tools/tests/test_core.py`: `test_unreal_import_validation` (pass / fail-without-meshes)
    and `test_unreal_engine_stage_runs_with_fake_provider` (end-to-end `prop-3d-unreal` plan+run).

## Unreleased: session 7, 2026-12-19

### Added
- Milestone D providers (implemented, not downloaded; all report `not-installed` until the installer
  agent provides the tools — nothing is downloaded from Apollo):
  - `backend/tools/core/providers/trellis.py`: `trellis-cpp` (http, `mesh.generate.from-image`),
    localhost-only server; never starts or downloads anything.
  - `backend/tools/core/providers/ace_step.py`: `ace-step` (python-worker, `audio.generate.music`),
    local ACE-Step 1.5.
  - `backend/tools/core/providers/ffmpeg_audio.py`: `ffmpeg-audio` (local-process, `audio.process`) —
    loudness/true peak per ASSET_QUALITY §4.
  - `backend/tools/core/providers/twod.py`: `2d` (local-process, `image.pack.atlas` + `image.check.2d`) —
    block size, palette, tile repeat, colour space; Pillow optional.
  - `backend/tools/core/providers/unreal.py`: `unreal-import` (engine, `engine.import-check.unreal`).
  - `backend/tools/core/providers/comfyui.py`: `comfyui` (http, localhost-only, `--offline`, no Manager,
    safetensors/GGUF only — SECURITY.md §5).
  - `backend/tools/core/providers/meshy.py`: `meshy` (remote=True, per-run opt-in, MESHY_API_KEY).
  - `backend/tools/core/providers/__init__.py`: all seven registered in `default_registry()`.
  - `backend/tools/core/validation.py`: `validate_2d` + `validate_audio` profiles added to `PROFILES`.
  - `docs/INTEGRATION_CONTRACT.md`: pagan/segan marked verified; provider→capability map added.

- `backend/tools/tests/test_core.py`: 5 new validation tests (2D block size/palette/Pillow-skip,
  audio true peak/loudness).

- Fixed: `backend/tools/core/providers/ffmpeg_audio.py` loudness/true-peak parser matched neither
  ffmpeg's summary line (`I: -21.8 LUFS`, value is the token after `I:`) nor its true-peak block
  (`Peak: -18.1 dBFS` under a `True peak:` header), so `integrated_lufs`/`true_peak_dbtp` never
  populated and `_passes` always returned True. Parser now reads the summary `I:` line and the
  `Peak:` line; verified against real ffmpeg output.
- `backend/tools/tests/test_d34.py`: 5 real-run provider tests for D3 (`ffmpeg-audio`) and D4
  (`2d` atlas pack + 2D checks, incl. a failing block-size case), skipped when ffmpeg/Pillow are absent.

## Unreleased: session 6, 2026-12-19

### Added
- D5 `character-3d`: import a mesh → skin-safe cleanup → Blender Rigify rig → validate → Godot engine check → package.
  - `backend/tools/core/blender_scripts/rigify_character.py`: builds a metarig scaled to the mesh, generates a Rigify rig, binds
    the mesh with automatic weights, exports a rigged GLB (skeleton + skin weights).
  - `backend/tools/core/providers/rigify.py`: `blender-rigify` provider (`mesh.rig`); deterministic tooling (not generative AI).
  - `backend/tools/core/validation.py`: `validate_character_3d` profile — like prop-3d plus a required `skin.present` check.
  - `backend/tools/core/pipelines.py`: `character-3d` pipeline (source → inspect → process → rig → validate → engine-import → engine-check → package).
  - Provider registered in `default_registry()`; `mesh.rig` capability added to `docs/INTEGRATION_CONTRACT.md`.
- `backend/tools/tests/test_core.py`: 2 character validation tests (rigged passes / unrigged fails) plus
  `RealCharacterRigTest` (real Blender rigify run end to end, `character-3d` → `exported`).

- PAGAN + SEGAN real-build verified (KNOWN_ISSUES #14–15 follow-up from session 2):
  - `backend/tools/core/providers/textart.py`: PAGAN `_after_init` hook creates a default palette after
    `pagan-gen init` so `build` works; PAGAN/SEGAN `requirements.evidence` updated from "unverified" to
    measured (macOS arm64); licence records note code LICENSE read (Apache-2.0).
  - `backend/tools/tests/test_textart.py`: `PaganBuildTest` (sprite build → PNG, refused without source) and
    `SeganBuildTest` (sfx build → WAV, FREESOUND_API_KEY scrubbed); 13 tests total, all real where the tool
    is installed.


- D1 `prop-3d-from-brief`: brief → concept image → background removal → prop-3d mesh → exported.
  - `backend/tools/core/providers/mflux.py`: `mflux-flux2` provider (`image.generate`) runs FLUX.2 Klein 4B
    via MFLUX/MLX; weights cached from black-forest-labs/FLUX.2-klein-4B (Apache-2.0), measured ~10.5 GB
    peak MLX memory, ~23 s for 512×512 on M1 Pro 16 GB.
  - `backend/tools/core/providers/birefnet.py`: `birefnet` provider (`image.remove-background`) runs
    BiRefNet (MIT) on torch/MPS in `~/.venv/mlx315/bin/python`; removes the background to an RGBA cutout,
    ~5 s per 1024×1024 image.
  - `backend/tools/core/ai_scripts/birefnet_cutout.py`: BiRefNet inference script.
  - `backend/tools/lib/ai_defaults.py`: `mlx_venv_python()` helper.
  - `backend/tools/core/pipelines.py`: `prop-3d-from-brief` pipeline (stages concept → cutout → source
    → inspect → process → validate → preview → engine-import → engine-check → package); refactored the
    shared prop-3d tail out of `_prop3d_stages`.
  - Providers registered in `default_registry()`; MFLUX flagged generative_ai for Steam disclosure.
- `backend/tools/tests/test_d1.py`: 4 real-run unit tests against cached weights (MFLUX generate,
  BiRefNet remove-background, plus detect checks).

## Unreleased: session 5, 2026-12-18

### Added
- D9 Steam AI-content disclosure export: `backend/tools/core/disclosure.py` builds a JSON and a
  Markdown report listing which exported assets were made or changed with generative AI, and how,
  plus their licence components, for Steam's Content Survey. Deterministic compilers (KILN,
  PAGAN, SEGAN, Blender scripts) are listed as tools, not generative AI.
- CLI: `asset disclosure <id> [--version] --to <dir> [--format both|json|md] [--json]` writes
  `report.json` and `report.md`; verified against the real C6 export
  (`/tmp/apollo-c6-lib/lantern-prop-076553 v0001`: Pixal3D flagged generative AI, Blender/Godot/
  file-import listed as deterministic tools).
- `Provider.generative_ai` flag (+ `is_generative_ai()`, exposed in `describe()`); Pixal3D set to
  generative_ai=True in `default_registry()`.
- `backend/tools/tests/test_disclosure.py`: 6 unit tests (generative AI vs deterministic tools,
  non-exported versions skipped, blocked licences flagged, library aggregation, Markdown output).

## Unreleased: session 4, 2026-12-18

### Added
- Preview thumbnails for asset cards: `backend/tools/core/blender_scripts/preview_thumbnail.py`
  renders a square transparent PNG from the processed mesh via Blender; new `BlenderThumbnail`
  provider (`render.preview.png`) runs as an optional stage in `prop-3d`; `AssetCard` renders the
  thumbnail served from `/api/assets/<id>/file`, with the Box icon as fallback.
- Interrupted-version detection: `Library.interrupted()` flags a `running` version whose lock's owner
  process is gone; exposed on `asset show`/`asset list` and surfaced in the UI as an amber
  "Interrupted" badge with a Resume button.
- Licence deny-list extended with the disqualified models from `docs/RESEARCH/LICENSING.md` §3:
  BRIA RMBG-2.0 (and rembg's default), HY-Motion, AudioX, TangoFlux, MMAudio, Woosh, ThinkSound,
  F5-TTS, XTTS-v2, Higgs Audio v3, VibeVoice, IndexTTS2, YuE/YuE2, MoMask/MotionGPT/T2M-GPT/
  HumanML3D (AMASS-trained), Kimodo-SMPLX-RP, Gaea Community, Tripo/Meshy free-tier outputs.
- CI workflow `.github/workflows/ci.yml`: GitHub Actions matrix on ubuntu/windows/macOS running
  `typecheck`, `lint`, `vitest`, `next build`, and the Python unit tests.

### Fixed
- Reconstructed `backend/tools/core/cli.py` after it was accidentally truncated; `registry` and
  `pipelines` are now in scope for `asset run|resume`/`pipeline plan`.

### Changed
- `require_commercial` deny-list patterns cover the new disqualified models; `check_model_name` unit
  tests extended with clear-model negative cases (FLUX.2-klein-4B, BiRefNet, Kokoro-82M, trellis.cpp,
  Pixal3D, Blender must not match).

## Unreleased: session 3, the prop-3d vertical slice, 2026-12-18

### Added
- Studio core in `backend/tools/core/`: file-based asset library with versions and atomic writes,
  pipeline engine (DAG, persistent stage state, resume by checksum, cancel, idempotent retries,
  optional stages, completion levels), `prop-3d` validation profile and Godot import check,
  Godot packaging with `asset-manifest.json`, `validation.json` and `LICENSES.md`.
- Providers: Blender procedural props (crate, barrel, rock), Blender mesh processing, Godot import check,
  Pixal3D via AssetFurnace — now run through `prop-3d`: `lantern-prop-076553 v0001` → `exported`
  (`source=image`, 604.84s; recorded in `docs/RESEARCH/HARDWARE.md` §4).
- CLI: `hardware`, `provider list|check`, `pipeline list|plan`, `asset new|list|show|run|resume|export`.
- Web app: Studio home, Assets library, New asset (live plan preview, revisions), asset detail
  (versions, stages, validation, licences, provenance, export), Providers page; API routes under
  `/api/studio`, `/api/assets` (including `/api/assets/<id>/file`, confined to the asset's version folder),
  `/api/uploads`.
- `components/studio/glb-view.tsx`: GLB viewer on plain three.js (works under React 19).
- `backend/tools/tests/test_core.py`: 28 tests, including a real Blender + Godot crate run.

### Fixed
- Jobs: argv passed to `startJob` was ignored (commands ran as `asset run asset run …`); light jobs never
  launched; jobs never left `running`. Job launcher is now a Python wrapper (no `/bin/sh`), with
  Windows tree-kill.
- `useProjectUrl` returned a new function each render, which made the new-asset page re-plan in a loop.
- `tail()` returned a Promise typed as a string; job outputs listed root folders instead of files.
- Web app and Python tools disagreed on the `source-assets` folder; `project.json` used absolute macOS paths.
- Python schema test depended on the working directory.
- GLB reader measured skinned meshes with the mesh node's transform (glTF says to ignore it).

### Changed
- `/create` redirects to `/assets/new`; `components/model-wizard.tsx` and `components/quick-create.tsx`
  removed (they drove commands that do not exist). Sidebar regrouped: Studio, Work, Setup, Advanced.
- Files page previews models with the new viewer.

- Retired `components/model-viewer-three.tsx` (fiber + drei + turntable recorder) in favor of `components/studio/glb-view.tsx`
  (plain three.js 0.168). `compare-view.tsx` now renders two independent `GlbView`s; linked-camera sync was dropped.
  `components/model-viewer.tsx` deleted (unused; `@google/model-viewer` needs three ^0.183).
- `npm run lint` passes (24 errors in `model-viewer-three.tsx` are gone with the file).
- C6: real Pixal3D image-to-3D run through `prop-3d` (`source=image`), `lantern-prop-076553 v0001` → `exported`;
  recorded in `docs/RESEARCH/HARDWARE.md` §4.

### Known
- `@google/model-viewer` 4.4 needs three ^0.183 and is unused (`components/model-viewer.tsx` deleted, KNOWN_ISSUES #17).
- Remaining peer warnings: eslint 10 vs older eslint plugins (pre-existing).

## Milestone A (foundation and decisions), 2026-12-18

### Added
- Documentation set: product vision, repository audit, research (3D, 2D, audio, characters/VFX/worlds)
  with licence and hardware findings, architecture, integration contract, plugin SDK, pipelines, asset
  quality, security, testing, development, roadmap, known issues, ADRs 0001–0006, agent handoff.
- Agent rules in `AGENTS.md`.
- First core modules in `backend/tools/core/` (hardware probe, licence records, provider contract,
  GLB reader, process runner, program locator, Blender scripts); wired and tested in session 3.

- Built-in providers for three local text-to-asset compilers (`backend/tools/core/providers/textart.py`):
  `kiln3d` (KILN, kiln3d.dev: text → GLB; real builds tested on macOS arm64), `pagan` (PAGAN, pagan.top:
  text → sprite sheet) and `segan` (SEGAN, segan.top: text → WAV/OGG). PAGAN and SEGAN are written from their
  docs and have not been run. New capabilities `mesh|image|audio.compile.from-text`. Tests in `test_textart.py`.
- Integrations page lists KILN, PAGAN and SEGAN with their installed version.
- `docs/RESEARCH/text-compilers.md`.
- Planned 2D and audio checks in `docs/ASSET_QUALITY.md` §4 (block size, palette, tile repeat, anchor,
  colour space; true peak and loudness), and roadmap D9: Steam AI-content disclosure export.

### Fixed (docs)
- Audio loudness targets: −24 LUFS ±2 by default (the game's audio direction), not −16/−14 LUFS.

### Changed
- Requirement: Windows, Linux and macOS on any hardware (ADR 0002).

## 0.1.0: initial import (c4753cf)
Local web tool for a game's asset pipelines and agents.
