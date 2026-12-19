# Repository audit

Audit date: 2026-12-18. Commit audited: `c4753cf` (single commit, `main`, clean tree).
Auditor: Claude Code (Opus 5.5). Reference machine: MacBook Pro, Apple M1 Pro, 16 GB, macOS 27.3, 139 GB free.

## 1. What the repository is

Apollo is a local web tool, extracted from a game repository (`trial-of-the-gods`, set through
`STUDIO_REPO_ROOT`), for running that game's asset pipelines and coding agents.

| Layer | Stack | Size |
|---|---|---|
| Web app | Next.js 16.5.3 (App Router, `proxy.ts` instead of middleware), React 19.3, Tailwind 4, shadcn/ui (Radix), three.js / react-three-fiber, `@google/model-viewer`, `@gltf-transform/core` | ~5,500 lines TS/TSX |
| Backend | Python package `backend/tools`, stdlib only, run as `python -m tools <domain> <cmd>` | ~2,000 lines |
| Tests | vitest (2 files, 21 tests), Python `unittest` (2 files, 11 tests) | |
| CI | none | |

### Architectural boundaries (as found)

- **The CLI is the contract.** `python -m tools.lib.schema` prints every argparse command as JSON;
  the web app draws forms from it (`components/command-form.tsx`) and builds argv from it
  (`lib/argv.ts`). The browser never sends a command line. This is a good boundary and is kept.
- **Jobs** are detached processes (`lib/server/jobs.ts`), one folder per job under `.data/jobs/<id>/`
  (`record.json`, `log`, `exit`). A 2-second scheduler tick (`lib/server/scheduler.ts`) runs
  queued "heavy" jobs one at a time (`lib/lanes.ts`) and starts follow-up jobs; actions are claimed
  with an atomic `mkdir`.
- **Agents** (`lib/runners.ts`, `lib/server/agents.ts`): Claude Code, OpenCode, oh-my-pi, Hermes
  driven through their headless modes, with threads, sessions, permission prompts routed back to the
  UI through a one-tool MCP server (`backend/tools/studio/mcp.py`).
- **Security boundary** (`proxy.ts`): answers only on localhost hosts, rejects cross-origin
  requests (Origin, `Sec-Fetch-Site`), optional remote access behind `STUDIO_TOKEN` + `STUDIO_HOSTS`.
  File reads go through `resolveReadable` (path-traversal checks). This is sound.
- **Licence guard** (`backend/tools/lib/licences.py`): a deny-list of non-commercial / EU-excluding
  models and a check of AssetFurnace `.provenance.json` records (sha256 + `commercial-clear`).

## 2. Baseline checks (run 2026-12-18)

| Check | Result |
|---|---|
| `npm run typecheck` | pass |
| `npm run lint` | **fail**: 24 errors, 117 warnings. All 24 errors are in `components/model-viewer-three.tsx` (React-compiler rules: refs read during render, setState in effect, `useThree` in callback, a TS namespace) |
| `npx vitest run` | pass, 21/21 |
| Python `unittest tools.tests.test_studio tools.tests.test_schema` | **fail**: 1 error. `test_command_line_prints_json` runs `python -m tools.lib.schema` with `cwd` = game repo, where `tools` is not importable |
| `next build` | not run in the audit (run after changes; see `docs/AGENT_HANDOFF.md`) |

## 3. Working, broken, and unfinished

### Working
- Job lifecycle on macOS/Linux: start, log, exit code, cancel (process group), queue for heavy jobs.
- CLI-driven forms ("All tools") for the commands that exist.
- Agent conversations, permission routing, thread branching/export.
- Connected-tools page (health of Kiln Studio, AssetFurnace, Blender, etc.).
- `validate godot` / `validate unreal` (operate on the game repo).

### Broken (confirmed)
1. **Create page drives commands that do not exist.** `image *`, `audio *`, `content *`, `metahuman *`,
   `asset *` and `model *` were left behind in the game repo when the backend was extracted. The
   backend CLI only has `manifest`, `test`, `validate` and `studio`. `QuickCreate` renders an empty card
   for a missing command; the 3D `ModelWizard` cannot run any step.
2. **Two different `source-assets` folders.** Python resolves paths from
   `backend/tools/config/project.json` (`~/apollo/source-assets`); Node resolves them from
   `<repo>/tools/config/project.json`, which no longer exists, so it falls back to
   `<game repo>/source-assets` (missing). The Library, Models and job-output pages look in the wrong place.
3. **Job outputs are not "what the job made".** `jobOutputs()` lists the top level of each output root,
   ignoring the job's time window, despite the README's claim.
4. **`tail()`** returns a Promise cast to `string`.
5. **Not cross-platform.** Jobs run through `/bin/sh -c` and are cancelled with `kill(-pid)`; neither
   exists on Windows. `project.json` holds absolute macOS paths (`~/...`).
6. `startJob` ignores its `force` and `env` options.
7. README duplicates its Settings section and gives two different default ports (4850 vs 4851).

### Unfinished / missing relative to the product vision
- No asset model: assets are loose files plus per-tool provenance sidecars.
- No provider registry or capability model; integrations are hard-coded health probes.
- No pipeline engine; multi-step work is chains of follow-up jobs.
- No hardware model.
- No validation framework beyond the two engine-specific checks.
- No engine packaging/export.
- No CI.

## 4. External tools present on the reference machine (verified by inspection)

| Tool | Evidence |
|---|---|
| Blender 5.3.0 | `/opt/homebrew/bin/blender --version` |
| Godot 4.7.2 | `godot --version` |
| ffmpeg / ffprobe | on PATH |
| AssetFurnace (image-to-3dlab) | `~/assetfurnace`, commit `019edc4` (2026-12-05), Pixal3D C++ CLI built, weights present |
| Pixal3D real run | `~/assetfurnace/test_character.provenance.json`: 511 s total on this machine, res 1024, 8 steps, classified `commercial-clear` by AssetFurnace (licence: MIT code+flow weights; DINOv3 License for the bundled encoder) |
| ACE-Step 1.5 | `~/ACE-Step-1.5`, checkpoints `acestep-v15-turbo`, `acestep-5Hz-lm-1.7B` |
| MLX venv with mflux | `~/.venv/mlx315` |
| HF cache | FLUX.1-schnell, FLUX.2-klein-4B (mflux 4-bit), Kokoro-82M, Chatterbox-turbo, Dia-1.6B, Depth-Anything-V2-Small, faster-whisper |
| blender-kiln Claude plugin 3.0.0 | `~/.claude/plugins/cache/blender-kiln` |
| ComfyUI | **not installed** |

## 5. Risks

| Risk | Severity | Note |
|---|---|---|
| UI promises pipelines the backend does not have | High | Fixed in this session by showing them as unavailable (see CHANGELOG) |
| Windows unsupported by the job runner | High | New requirement (2026-12-18): Windows, Linux, macOS on any hardware |
| Machine-specific absolute paths | Medium | `project.json` |
| Licence deny-list is regex on names | Medium | Allow-list with evidence is safer; the new provider registry records licences per provider |
| `cwd`-dependent Python test | Low | |
| Agents run with the user's permissions | Medium | By design; documented in `docs/SECURITY.md` |
| Lint errors in the 3D viewer | Low | Behaviour works; React-compiler rules violated |

## 6. Decisions taken from this audit

- Keep the stack (Next.js UI + stdlib Python CLI backend). The CLI-schema contract and the job folder
  model are good and are extended, not replaced. See `docs/DECISIONS/0001-keep-stack-extend-cli.md`.
- Put the new core (asset library, provider registry, pipeline engine, validation, hardware) in the
  Python backend, so it is usable from the CLI, from agents, and from the UI alike.
