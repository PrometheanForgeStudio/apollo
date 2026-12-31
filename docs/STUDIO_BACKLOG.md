# Studio backlog

Written 2026-12-28. Every proposal from an outside review of Apollo (a ChatGPT conversation of that
date), so none is lost. Priorities are in `ROADMAP.md`; an item here is not a decision to build it.

Marks: **[x]** there already, **[~]** partly, **[ ]** missing, **[?]** not checked. The marks come
from the docs, keyword searches and the code touched while writing this, not from a full audit.

## 1. Principles

- [x] The game is the source of truth: files, Git history, design, assets and build setup work without Apollo.
- [x] Agents do real work: inspect, change, launch, observe, iterate.
- [~] Every important action is verified: a successful tool call is not a working feature.
- [x] People keep control: branches, review and approval before consequential changes.
- [x] No engine, model or AI company is required.
- [x] Keep the three layers; no rewrite, no new framework for orchestration.
- [~] Free and open source first; no paid API needed. Paid providers only where they materially help.
- [ ] Offline tests: local-first is a goal until each stage has been run without a network.

## 2. From brief to build

**Brief**
- [ ] A structured brief: engine and version, platforms (from the game's export setup), player experience, loop, scope, limits, acceptance criteria, assumptions, open questions.
- [~] The agent asks only what would change the game, and records reversible assumptions.
- [ ] The person approves the direction, or allows autonomous planning within a set scope.

**Design**
- [x] Design pages and task planning tools.
- [?] Pages cover mechanics, controls, levels, art, audio, UI and accessibility, architecture, testing, asset needs.
- [ ] A readiness check: required sections, open decisions, contradictions, things the engine or pipelines can't do.

**Plan**
- [ ] A production plan from the brief: mechanics, scenes, levels, assets, audio, UI, tests, exports.
- [ ] A first vertical slice: player, movement, an obstacle or enemy, short level, respawn, goal and win, placeholders, basic sound and UI, test and export. In 3D: a space, character, camera, one interaction, an end state.
- [~] A task dependency graph, and a scheduler that starts only ready tasks. *(dependencies refuse a build; nothing starts tasks by itself)*

**Assets for a task**
- [ ] Each request states its use, limits, style references, formats and acceptance criteria.
- [ ] Code goes on with approved placeholders while slow assets are made.

**Build**
- [x] One branch and worktree per task; the diff is read before merge.
- [ ] Task-limited write access.
- [ ] Before dispatch, know the base commit, files the task may change, what it depends on, and overlap with other tasks.
- [ ] Tasks that overlap run one after another; nothing is silently overwritten.
- [ ] Checks run automatically before review.
- [ ] A thin coordinator that calls `builds.py`, `play/` and the run code; it doesn't redo worktrees or processes.

**Play**
- [x] Start, picture, input, log, tests, stop; also on a branch.
- [ ] Wait for a real "ready" signal, or a bounded startup check.
- [ ] Save pictures, input sequence and logs against the task and revision.
- [ ] Show the player can do the intended action and reach the expected result, not only that the game starts.

**Fix**
- [ ] A structured defect report: expected, observed, evidence, required fix, regression tests.
- [x] A limit on attempts per defect; after it, the task is blocked with its evidence.

**Ship**
- [ ] Integration tests after merge.
- [x] Export with the engine's own presets.
- [~] Check the built file exists, start the built game, smoke-test it.
- [~] Record revision, build log, output place and known limits.
- [ ] A final report: remaining defects, licences, provenance.
- [ ] Know which assets and code changes are in each tested build.

## 3. Tasks, runs and evidence

- [~] Task contract: id, project, kind (code, design, asset, audio, test, export), inputs, acceptance criteria, permitted files, failure conditions, agent and resources, approvals, outputs, verification, status. Versioned schemas.
- [ ] States: planned, ready, running, verifying, review, completed; plus failed, cancelled, rejected, blocked, retrying.
- [ ] "The agent finished" and "the result was verified" are kept apart.
- [ ] A run that timed out or failed may still hold useful output: keep it for a person to look at.
- [ ] Separate task (the goal), run (one attempt) and artifact (an output).
- [~] Levels of success kept apart: process ended well, outputs exist, checks passed, tests passed, person reviewed.
- [~] Labels: generated, validated, engine-imported, runtime-tested, export-verified, human-approved. Assets have levels; game changes don't.
- [~] A verification record: ids, source and parent hashes, checks and results, engine and tool versions, logs, pictures, warnings, skipped checks, approvals.
- [~] Task state, artifacts, approvals and evidence survive restarts.
- [ ] Idempotent dispatch and retries; no duplicate work or conflicting approvals.
- [ ] Consider SQLite only if file records can't give atomic state changes. A server database only for shared use.
- [~] Acceptance criteria and dependencies with a versioned or compatible `tasks.json`. apollo#62 adds `criteria` to `apollo.tasks/1`; older builds keep the field.
- [~] Acceptance criteria that run where possible: a test on the branch reports each one. The agent
  writes that test, so a person still reads it.
- [ ] An evaluator that runs the existing checks against the criteria and reports missing evidence, never assumed success.
- [ ] Game tasks, asset runs and exports linked: each attempt and its evidence point to a task and revision.

## 4. What "playable" means

An acceptance profile per milestone, versioned. For a platformer slice:

- [ ] Project starts and reports ready; main scene loads.
- [ ] Input changes the player; movement, jumping and collision work.
- [ ] The goal is reachable and the win screen appears.
- [ ] No critical errors in the log.
- [ ] Export succeeds and the exported game runs.
- [ ] Each check says how it is verified: scene assertion, scripted playthrough, test fixture, log severity rule or build check.
- [ ] Feel, looks and fun stay with a person's playtest.

## 5. Web app

- [~] A run view: stage, progress, agent or provider, files, approvals, verification, cancel and retry, logs and failure reasons.
- [ ] A per-feature view: task, revision, criteria, test status, pictures, open issues.
- [x] API client generated from the server.
- [?] Contract tests for starting a run, approving a gate, reading its evidence.
- [~] State recovered from the server after reload or reconnect.
- [x] Change events only tell the page to reload; files are the record.

## 6. Assets: shared

- [x] One pipeline engine for app, assistant, agents and command line; declared inputs, timeouts, retries, optional stages, gates.
- [x] Library with versions, parents, checksums, licence records.
- [~] Versioned provider contracts: operations, input and output schemas, system and hardware needs, licence, network and data sent, resources and timeouts, cancel, reproducibility.
- [ ] Versioned check profiles per category, each naming required checks.
- [~] Every report says what ran, what was skipped and why; warnings are not errors.
- [~] Cache key: inputs, tool and model versions, parameters, check policy.
- [~] Provenance through transformations (which model, prompt, picture and script made this).
- [ ] When a source changes, list what must be redone or checked again.
- [~] A game pins the exact asset versions it uses; defects become new versions.
- [ ] Trace a defect in a game back to the asset version, provider, settings, source revision and check results.
- [~] Licence status comes from licence records and policy, never from what an agent says.
- [ ] Before building a category, write its contract: stages, provider capabilities, settings, outputs, gates, failure cases, tests. Suggested first: `sprite-2d`, `sprite-sheet-2d`, `character-3d`, `prop-3d`.
- [ ] Category-specific metadata as a versioned manifest extension.
- [x] Code, weights and output licences recorded apart.
- [ ] Label a category experimental until it meets section 14.

## 7. 2D

**Sprite**
- [x] Brief or picture, generation, background removal, cleanup.
- [?] Crop, size, alpha, anchors and pivots, colour profile checks.
- [?] Import into the engine and see it in a game.

**Sprite sheets and animation**
- [~] Animation names, frame count, rate, canvas and anchors.
- [ ] Align frames, order them, drop accidental duplicates.
- [~] Pack to a sheet or keep frames; write animation data.
- [ ] Check frame bounds, transparency, pivots; play it in the engine.
- [ ] Package a preview and the provenance record with the animation.
- [ ] A separate path for bone-based 2D: bones, weights, attachments, deformation tests.

**All 2D**
- [?] The file decodes and is the format it says; atlas references and coordinates are valid.
- [ ] Flag for a person's eyes what checks can't decide.

**Tilesets**
- [~] Concepts, tiles, grid fit, seam and repeat checks, palette, atlas. *(`tileset-2d`: no palette limit)*
- [~] Edge and corner adjacency, collision data, tile ids. *(tile ids only)*
- [ ] No unwanted padding or broken transparent edges; consistent colour space.
- [ ] A sample map drawn in the engine.

**UI and textures**
- [~] Icons, panels, nine-slice, cursors, UI states, tiling textures. *(icons by `sprite-2d`, tiling textures by `texture-pbr`)*
- [ ] Text is drawn by the engine, not baked into pictures, so it can be translated.

## 8. 3D

**Props**
- [x] Source, inspect, process, check, engine check, package.
- [x] A skipped engine check never reads as engine-verified.
- [~] Broken test models and failed imports must fail the checks.

**Brief to model**
- [~] An asset specification: shape, size, style, use, triangle budget.
- [x] Concept and views approved before the model is made.
- [ ] A check that the views agree with each other and the model with the concept.
- [~] UVs, textures and materials; LODs and collision when needed.

**Characters**
- [~] Specification: anatomy, proportions, topology, skeleton, engine.
- [~] Rig, skin checks (no unweighted points, no bad deformation at test poses, joint limits).
- [~] Clips: length, frame rate, root motion and in-place handled on purpose.
- [~] Import and play in the engine; humanoid bone mapping.

**Environments**
- [ ] Brief, blockout, modular plan, props, terrain, materials, assembly, lighting, collision, LODs, preview, package.
- [ ] The scene references approved asset versions.
- [ ] Checks: scale, missing references, collision cover, draw calls, geometry and texture budgets, LOD changes, can it be walked, does it load.
- [ ] Start with one small modular room, not a world.

**Materials and VFX**
- [~] Maps (colour, normal, roughness, metallic): colour spaces, sizes, references, engine fit. *(`texture-pbr`: estimated normal and roughness; metallic is one value)*
- [ ] VFX names its runtime system (particles, shaders, meshes, flipbooks); a picture is not an effect.
- [ ] Per-engine support reported honestly.

**Audio**
- [~] Format, duration, loudness, loop behaviour.

## 9. Providers and routing

- [x] Deterministic local tools first, local models second, paid services only when asked.
- [x] Consent per run for remote providers.
- [~] Show what data leaves, the expected cost, and whether a local way exists.
- [?] Record provider, model, cost and licence for each paid run.
- [~] Choose by capability, hardware, quality, time, cost, licence, privacy, reproducibility.
- [ ] Fallback to another provider after a failed check, with bounded retries; never to a remote one without consent.
- [ ] Judge a model on real game assets, not on demos or because it is new.
- [ ] Rank providers by how often their output is accepted per category, not only by whether they are installed.
- [ ] A quota error stops; a timeout alone doesn't switch.
- [ ] Say plainly when no local model can do the job.
- [ ] Keep choosing a provider apart from deciding what work to do.
- [x] Pipeline core stays standard library; heavy SDKs sit behind processes.

## 10. Agents

- [x] External agents keep their own harness; Apollo gives them tools and approvals.
- [~] One adapter shape: inspect, execute, cancel, collect outputs, report status, close.
- [ ] An agent's "done" never counts as acceptance.
- [~] Specialist roles: producer, designer, programmer, artist, tester, reviewer, with task contracts between them.

## 11. Safety

- [~] Sandbox for agents and build scripts: writable folders, environment allowlist, containers or OS isolation where practical. *(partly: macOS, build scripts and headless branch runs; `SECURITY.md`)*
- [ ] A network and credential policy per executor; only the keys a provider needs.
- [ ] Separate permissions: read, write in scope, run commands, run the game, install, download, network, paid APIs, export, merge or publish.
- [~] An approval is tied to the exact action, revision and settings; a material change asks again.
- [x] Server listens on this machine only by default.
- [?] The first-account step is short-lived and can't be claimed after setup.
- [x] Paths are resolved, links included, before reading.
- [x] Programs get argument lists, not shell strings.
- [x] Privileged actions and decisions are in the audit log.
- [x] Permission to run a game doesn't allow installing packages.
- [x] Stopping a run ends the programs it started.
- [~] Agents' build scripts don't get API keys or tokens from the environment, but can still read files.
- [ ] A way to check reproducibility: tool versions, model availability, seeds and environment, not only a manifest.
- [x] Full-control MCP tokens are off by default; give them only to trusted tools.
- [~] CPU, memory, process and disk limits for heavy work.
- [~] Permission before game files are uploaded or money is spent.
- [ ] Test these where things run, not only in the docs.
- [ ] Don't claim isolation while an agent can still read the machine's files or credentials.

## 12. Engines

- [~] Two interfaces: assets (import, check, package) and running the game (detect, run, logs, input, tests, export).
- [ ] A certification run per engine and system: detect, launch, healthy, picture, input has an effect, a failing test is caught, a passing test and clean export, the export starts.
- [x] No shared lowest-common-denominator API; each engine keeps its own behaviour.
- [ ] Call a combination supported only when it passes. Godot on macOS proves only that.

## 13. Tests and measures

- [x] Unit and contract tests.
- [~] Integration: cancel, retry, approval, agent adapters, restart recovery.
- [~] Real games: mechanics, logs, pictures, tests, exported build.
- [ ] Failures: killed processes, full disk, interrupted generation, quota errors, hostile paths, permission limits.
- [ ] Measure: completion by task and provider, accepted at first try, repair attempts, accepted asset rate, time to an accepted asset and to a playable feature, cost per accepted result (failed attempts included), human fixes, offline completion, recovery, provenance completeness, asset check failures, build and test success, false success rate.
- [ ] Measure from completed tasks, not from what a provider or agent reports.

## 14. When a category is production-ready

Shared engine, resumes after interruption, versioned with provenance, checks pass, licences stated
honestly, the engine imports and uses it, one real asset tested end to end, failures tested,
systems, hardware and limits documented.

## 15. Order the review suggested

1. **Stabilise:** trace task, branch, run and approval states; find duplicates; test cancel and recovery; check permissions; fix the README page table and docs.
2. **Contract:** one schema for tasks, runs, artifacts and checks.
3. **Loop:** Dungeon Heart playtest and export presets merged; build, play, detect, fix, retest.
4. **Widen:** sandbox, provider policy, engine certification, then other engines.

Assets: harden 3D props, then sprites, then repeatable concept to 3D, then characters, then the rest.

Days 1 to 30: a Godot slice someone else can repeat from a clean project. 31 to 60: defects caught,
dependencies, repair limit, interruption tests. 61 to 90: compare with manual and hosted work, and
publish the project, method and limits.

Decision records it suggested: orchestration, storage, execution isolation, agents, verification,
engine support, model routing, evidence.

Code to audit first: `studio/builds.py`, `play.py`, `game_tools/`, `runs.py`,
`pipeline/tools/core/pipeline/`, `tools/lib/runjob.py`.

## 16. Position, users, others

- Own the production and checking layer between AI generation and a playable game.
- Line: "From idea to playable. From generated to verified."
- Strengths to build on: the asset-to-playable loop, local-first with any provider, traceable production.
- The lasting advantage is the checking system, which keeps its value as models change. Style consistency matters but is one part.
- Users: solo developers, developers using agents, small studios with privacy or cost limits. Not AAA.
- Others, with the review's answer (its claims about them were not checked): **Meshy** and other 3D
  generators: use as optional providers. **Ludo.ai:** go deeper into the real game. **Layer:**
  style consistency is one part, engine checks the difference. **Scenario:** a replaceable adapter.
  **ComfyUI:** integrate, don't rebuild a node editor. **Godot and Blender by hand:** show Apollo
  saves real time.
- Risks: others add full game creation or agent playtesting; Apollo stays a thin wrapper; local
  models disappoint; too many engines too early; "AI-made" read as "ready"; licence claims.

## 17. What the review advised against

- Replacing the Python pipeline, or building another agent framework.
- Moving every record to a database before knowing which changes need it.
- Kubernetes, a required cloud service, or a new queue service before the current one is judged.
- Forcing every engine into one runtime API.
- Claiming autonomous game making because assets generate or code runs.
- One large new orchestration subsystem in a single change.
- Changing what `apollo.tasks/1` means without a migration.
- Assembling large worlds before single assets and scene assembly are reliable.

## 18. Repos and ideas from a community article

Added 2026-12-31. Source: "How to Build Almost Anything with AI: 228 GitHub Repos, Skills & Prompts"
by @everyonebpup, <https://x.com/everyonebpup/status/2137120456121409974>. None of these repos was
installed or run. Licences are what GitHub reported for the **code** on 2026-12-31; model weights and
training data can have other terms.

**Rule for this list:** local first, on macOS, Linux and Windows. A hosted provider is the opt-in
fallback where a machine can't run the model. Platform notes come from READMEs, install files and
release builds; nothing was run.

**Local on all three** (release builds, packages or install steps exist for each)
- [ ] [Material Maker](https://github.com/RodZill4/material-maker) (MIT): procedural materials, possibly as a node.
- [ ] [build123d](https://github.com/gumyr/build123d) (Apache-2.0): scripted CAD (see the new repositories below).
- [ ] [HyperFrames](https://github.com/heygen-com/hyperframes) (Apache-2.0): video from HTML, for the video app.

**Local, but one or more systems not confirmed**
- [ ] [TripoSR](https://github.com/VAST-AI-Research/TripoSR) (MIT): image-to-3D; CUDA is optional, about 6 GB of GPU memory by default; macOS not stated.
- [ ] [Practical-RIFE](https://github.com/hzwer/Practical-RIFE) (MIT): in-between frames, possibly for sprites; the README mentions CPU runs.
- [ ] [agent-sprite-forge](https://github.com/0x0funky/agent-sprite-forge) (MIT): sprites with consistent size and animation cells.
- [ ] [godot-mcp-runtime](https://github.com/Erodenn/godot-mcp-runtime) (MIT), [unity-mcp](https://github.com/CoplayDev/unity-mcp) (MIT), [Unreal_mcp](https://github.com/ChiR24/Unreal_mcp) (licence not checked): engine bridges for playtests.
- [ ] [mesh-2-hair](https://github.com/vibegameengine/mesh-2-hair) (MIT): character hair, in a browser with WebGPU.
- [ ] [infinigen](https://github.com/princeton-vl/infinigen) (BSD-3-Clause): procedural environments (see section 8).

**A similar studio to learn from** (not from the article)
- [ ] [tripoSGGUI](https://github.com/cassieopeanuts/tripoSGGUI) (MIT): a local web app over TripoSG and Blender. Its README says it runs on CUDA, Intel Arc, AMD ROCm and Apple Silicon (MPS), with setup scripts for Windows, macOS and Linux. It had no GitHub stars on 2026-12-31 and nothing was run, so treat those claims as unproven.
  - [ ] TripoSG through MPS: check whether Apollo can offer it on a Mac.
  - [ ] Compare its rigging: skeleton presets, joints dragged into place before auto-rig, procedural clips, retargeting from CC0 packs.
  - [ ] Compare its export profiles for Godot, Unity and Unreal.

**NVIDIA GPU in the project's own instructions** (Linux or Windows; macOS needs another way)
- [ ] [UniRig](https://github.com/VAST-AI-Research/UniRig) (MIT): 8 GB. On macOS, an open pull request elsewhere reports running it on the CPU: <https://github.com/yoslo59/TRELLIS-Studio/pull/87>. **Try this first:** if it works, one rigger covers all three.
- [ ] [PartCrafter](https://github.com/wgsxm/PartCrafter) (MIT): separate parts, so a handle or door can move. 8 GB; Windows through a community fork; no macOS support found.
- [ ] [TripoSG](https://github.com/VAST-AI-Research/TripoSG) (MIT): image-to-3D, 8 GB. A community project reports macOS through MPS: <https://github.com/cassieopeanuts/tripoSGGUI>.
- [ ] [Puppeteer](https://github.com/Seed3D/Puppeteer), [MagicArticulate](https://github.com/Seed3D/MagicArticulate) (Apache-2.0): rigging; set up with CUDA 11.8.
- [ ] [WHAM](https://github.com/yohanshin/WHAM) (MIT): motion from video, tested on Ubuntu. Check the terms of the body model it depends on.

**Read the terms first:** [freemocap](https://github.com/freemocap/freemocap) is AGPL-3.0; GitHub could not classify the licences of [sam-3d-objects](https://github.com/facebookresearch/sam-3d-objects), [mpfb2](https://github.com/makehumancommunity/mpfb2) and [Remotion](https://github.com/remotion-dev/remotion).

**Hosted providers (opt-in per run)**

These come from a web search on 2026-12-31, not from the article. Prices and features were read on
comparison sites, not checked on the vendors' own pages; output terms were not checked. Apollo's
registry has Meshy (image-to-3D) and Hugging Face Spaces as remote providers.
- [ ] Meshy rigging and animation API, through the provider Apollo already has. Reported as humanoid only.
- [ ] Tripo API: auto-rig for more creature types, animation retargeting and part segmentation.
- [ ] PartCrafter, UniRig or Puppeteer on a hosted GPU (a Hugging Face Space or a rented worker). No hosted endpoint was confirmed.

**Skill collections to compare with Apollo's own** (licences not checked)
- [ ] [blender-game-skills](https://github.com/majidmanzarpour/blender-game-skills), [awesome-gamedev-agent-skills](https://github.com/gamedev-skills/awesome-gamedev-agent-skills).

**Ways of working**
- [?] A role for each reference image (silhouette, surface finish, camera and light), so one photo is not copied whole.
- [?] A/B revisions: change only the suspected cause, render both with the same camera and pose, keep both editable.
- [?] An independent reviewer looks at the result before it reads the builder's notes.
- [?] Test the reviewer with a deliberately broken asset, such as a foot off the floor.

**Possible new repositories**
- [ ] Parametric CAD on the node engine: [build123d](https://github.com/gumyr/build123d) (Apache-2.0) or CadQuery scripts in, STEP and GLB out, dimensions checked between revisions. It would also show the engine is game-free.
- [ ] For the video app: look at [HyperFrames](https://github.com/heygen-com/hyperframes) (Apache-2.0) before Remotion, because of the licence.
- [ ] A 3D viewer package: part picking, exploded view, A/B compare.
