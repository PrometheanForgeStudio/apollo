# Known issues

Confirmed problems, with workarounds. Updated 2026-12-18 (session 3). Source: `docs/REPOSITORY_AUDIT.md`.
Resolved issues stay listed with how they were fixed, so the audit trail is kept. Rows up to 20 predate
the move onto prometheus-shadcn (2026-12-25) and use its old paths.

| # | Issue | Impact | Workaround / plan |
|---|---|---|---|
| 1 | Create page offers `image`, `audio`, `content`, `metahuman`, `asset`, `model` commands that do not exist in `backend/tools` | Empty forms; 3D wizard cannot run | **Resolved (session 3):** `model-wizard.tsx` and `quick-create.tsx` removed; `/create` redirects to `/assets/new`, which only offers pipelines that exist (others are shown as planned) |
| 2 | Web app and Python resolve `source-assets` to different folders | Library/Models pages look in `<game repo>/source-assets` (missing) | **Resolved (session 3):** Node falls back to the backend's `project.json` and expands `~`; asset files are served by `/api/assets/<id>/file` from the library the Python tools report |
| 3 | Job runner uses `/bin/sh` and process-group kill | Jobs cannot start on Windows | **Resolved in code (session 3):** `tools.lib.runjob` wrapper; Windows cancel via `taskkill /T`. Verified on macOS only |
| 4 | `jobOutputs()` lists output-root top levels, not files the job wrote | Job "files" list is misleading | **Resolved (session 3):** walks the roots for files modified inside the job's time window |
| 5 | `tail()` returns a Promise typed as string | Callers may get `[object Promise]` | **Resolved (session 3):** `tail()` is `async` and callers await it |
| 6 | `backend/tools/config/project.json` holds absolute macOS paths | Not portable | **Resolved (session 3):** paths are `~/…`; `APOLLO_LIBRARY` overrides the library folder |
| 7 | 24 lint errors in `components/model-viewer-three.tsx` | `npm run lint` fails | **Resolved (session 3):** `components/model-viewer-three.tsx` retired in favor of `components/studio/glb-view.tsx` (plain three.js); lint passes |
| 8 | `test_command_line_prints_json` runs with `cwd` = game repo | Python suite has 1 error | **Resolved (session 3):** the test sets `cwd` itself |
| 9 | Godot 4.7.2 `--import` exits 0 on failure | Exit codes cannot be trusted | Godot check reads log and imported files (ASSET_QUALITY §2) |
| 10 | rembg defaults to BRIA RMBG (non-commercial) | Licence risk if used with defaults | Always pass an explicit model (BiRefNet); add to deny-list |
| 11 | README lists Settings twice and two default ports | Confusing | README rewrite (done 2026-12-18) |
| 12 | Character ML (UniRig, SkinTokens, Kimodo) is CUDA-only | No ML rigging/motion on Apple Silicon or CPU | Scripted Blender Rigify + CC0 libraries; ML as an optional NVIDIA worker |
| 13 | No CI | Regressions unnoticed | TESTING §5 |
| 14 | PAGAN and SEGAN providers (`backend/tools/core/providers/textart.py`) are written from their docs and have never run; KILN has run only on macOS arm64 | A PAGAN/SEGAN stage may fail on CLI or output-layout differences; Windows/Linux behaviour of all three unknown | Install with approval, run `tools.tests.test_textart`, add a real-build test like KILN's, record results in `docs/RESEARCH/HARDWARE.md` |
| 15 | SEGAN sample/Freesound use is detected by keywords in the source, not from the tool's credits | A sample-based sound could be recorded with the wrong licence | Such sources get an `unknown` licence record; read `segan sounds credits` before release |
| 16 | `@react-three/fiber` 8 / `@react-three/drei` 9 do not run under React 19 ("Cannot read properties of undefined (reading 'ReactCurrentOwner')") | Pages that import `components/model-viewer-three.tsx` crashed on load: `/models/[name]`, compare view, turntable recorder | **Resolved (session 3):** `model-viewer-three.tsx` retired; `glb-view.tsx` uses plain three.js 0.168, runs under React 19 without fiber or drei. Linked-camera compare sync was dropped — two viewers now orbit independently. Turntable recorder removed with `model-viewer-three.tsx` |
| 17 | `@google/model-viewer` 4.4 needs three ^0.183; the repo has three 0.168 | `components/model-viewer.tsx` fails to compile when imported (it was unused before session 3) | **Resolved:** `components/model-viewer.tsx` deleted; viewers use `GlbView` |
| 18 | Fixed in session 3, found while testing: `startJob` ignored the argv it was given (rebuilt it from command + args, doubling `asset run`); light jobs were never launched; nothing moved jobs out of `running`; `useProjectUrl` returned a new function every render, so the new-asset page re-planned in a loop | Jobs from the web app failed or hung | Fixed in `lib/server/jobs.ts` and `hooks/use-project-url.ts`; verified by creating and running an asset from the browser |
| 19 | Asset cards have no thumbnail (only an icon and file size) | Library is less scannable | Add a render stage (Blender or the Godot check) that writes `preview.png` |
| 20 | A version left `running` by a killed process stays `running` | The UI shows it as running forever | Show it as interrupted when its lock's owner process is dead; `asset resume` already recovers it |
