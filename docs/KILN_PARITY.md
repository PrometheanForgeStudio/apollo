# Feature parity with blender-kiln and Kiln Studio

Goal (owner, 2026-12-26): every feature of blender-kiln that Apollo lacks works natively in Apollo,
with any agent. Apollo must not depend on an installed Claude Code plugin.

Source read: blender-kiln 3.0.0 (`SKILL.md`, `references/studio.md`, parts of the server code).
Apollo's column comes from its docs and code. Neither was run for this list, except `studio.py
list`, `show` and `checks` on a copy of Kiln's example barrel.

## Projects and assets (owner, 2026-12-26)

A project is a folder, opened as in VS Code. It holds many assets. Each asset is created and changed
from its own workspace, as a model is in Kiln Studio. This comes before the Kiln features, which are
ported as far as that workspace needs them.

Today a project is a name for a game repository and a library folder in `<data dir>/studio/projects.json`,
with one active project for the whole server, and some pages read global paths from the pipeline's
`project.json`.

Layout (agreed, ADR 0008):

```
<folder>/
  apollo/
    project.json                 name, engine, settings
    .gdignore                    keeps Godot from importing every version
    assets/<asset-id>/           asset.json, v0001/, v0002/, exports/, later notes.json
    uploads/
```

- Open folder, recent folders, and one project per browser tab.
- Keys, models and tools stay global; everything about the game's assets is in the folder.
- Model files already in the folder can be added as assets. They are copied, never moved.
- An existing library stays readable and can be moved into a project.
- A change to an asset is always a new version, where Kiln overwrites the file.
- Notes belong to the asset and record the version they were made on.

## Reuse rules

- blender-kiln is MIT. Some of its tools and its motion clips come from AssetFurnace (Apache-2.0).
  Copied code keeps its notices, and each copied file records the source commit.
- Python that needs no dependency is copied and adapted. Kiln Studio's page (plain JavaScript) is
  rewritten in Apollo's web app.
- `AGENTS.md` rule 4 applies to every model and clip. UniMate is marked non-commercial by Kiln, so
  it is not ported as it is.

## Inventory

### Looking and reviewing

| Kiln Studio | Apollo today | To do |
|---|---|---|
| Model list with stages, folders, tags, thumbnails | library; Kiln models only with a `model.json` | list any project's models |
| Viewer: Draco models | no decoder | add |
| Shading modes, wireframe, grid, size, bones, preset views | orbit, grid, clip list | add |
| Compare two versions (slider, side by side) | version compare | one camera, slider |
| Pinned notes with screenshots, threads, statuses | Kiln's notes shown as text | new |
| Before and after of each note | none | new |
| History of versions and changes | asset versions | feed with renders |
| Checks: triangles, size, ground, textures, compression, licences | validation and licence gates | add the missing checks, with fixes |
| Reference photo fidelity | none | new |
| Live view while a model is built | run progress | show each stage's model |

### Producing and handing off

| Kiln | Apollo today | To do |
|---|---|---|
| Outputs: web, game, AR (USDZ), 3D print (STL, 3MF) | engine packages, Roblox | AR, print, FBX |
| Download sheet with licences | `LICENSES.md` in packages | per-output download |
| AR on a phone by QR code | none | new (opens a port on the local network) |
| Finishes (`KHR_materials_variants`) | skins, as new versions | finishes in one file |
| Variations of a model | none | new |
| Create form and import by drop | pipelines, upload | check for gaps |

### What the skill does

| Kiln | Apollo today | To do |
|---|---|---|
| Model from a brief by scripting Blender | none (procedural provider only) | new; see the decision below |
| Cleanup, optimize, convert existing files | parts of pipelines | pipeline stages |
| Texturing from CC0 scans (Poly Haven) | none | new |
| Marketplace search (Poly Haven, Sketchfab) | none | new; record each licence |
| Review rounds by a fresh reviewer | approval gates | review stage |
| Rig and animate | SkinTokens, preset clips, quadrupeds | keyed props |
| Batch mode | run queue | batch from a list |

## Not copied

Kiln Studio's "Ask Claude" worker, approval hook and account settings. Apollo's chat already does
that job, with a choice of agent and its own approvals.

## Order

Each phase ends with a real run, recorded, its page in the studio and its MCP tools.

1. **Projects:** open a folder, recent folders, the layout above, assets inside it, adding existing
   files, moving an old library.
2. **Asset workspace:** one page per asset with the viewer (Draco decoder, modes, sizes, bones),
   versions and compare.
3. **Change:** pinned notes, an agent acts on them, a new version, before and after.
4. **Create:** from a brief or a picture, with the neutral skill, Blender MCP setup from the app and
   review rounds.
5. **Finish and hand off:** checks, optimize and convert, AR, print, FBX, download sheet, phone
   preview.
6. **The rest:** finishes, variations, Poly Haven textures, marketplace search, batch.
7. **Prove:** one prop end to end with Claude Code, Codex and Apollo's own assistant.

## Decided

Agents may write Blender scripts to make and change models, within the limits of ADR 0008.

## Progress

All seven phases are built except phase 7's real-agent proof. The "Apollo today" column above is
what Apollo had before the port.

Ported: the viewer and workspace, pinned notes with screenshots, create and change by approved
script (also rigged characters), skills for any agent, review renders, UV, print and fidelity
checks, GLB/FBX/USDZ/STL/3MF downloads, flattening and the fit test, LODs, a compressed web copy, finishes, duplicates as
variations, photo projection, Poly Haven textures and models, adding project files.

Added after the first port (branch `feat/kiln-phone-market`):

| Kiln | In Apollo | How far it is proven |
|---|---|---|
| Blender live view | `common.live()` in a change script shows the model on the asset's page | a real run showed three states |
| AR on a phone by QR code | "View on a phone": a second server on the local network, one link, 15 minutes | page and files fetched on this computer, QR codes read by Apple's detector. **No phone tried.** No finish picker |
| Sketchfab and Poly Pizza | "From a marketplace", `search_market`, `get_market_model`; a person approves each download | Sketchfab search and listing are live. **No download with a key; Poly Pizza never called** |
| AI generation through HuggingFace | remote providers `hf-flux` (FLUX.1-schnell) and `hf-trellis` (TRELLIS), opted in per run | FLUX ran live. **TRELLIS never finished**: the anonymous quota was used up |

TRELLIS.2, Kiln's first choice, is not used: its Space reserves 240 s of GPU per call and an
anonymous user has 120 s a day.

Not ported:

| Kiln | Why |
|---|---|
| Kiln Studio driving the open page | not chosen |
| UniMate motion | non-commercial licence |

Proven once (2026-12-26): a fresh Claude sub-agent, given only the MCP server, read the skills,
built a crate, reviewed the renders, fixed the lid and left every approval to the person. A script
read and approved them in its place. `qwen3:8b` on Ollama called the create tools but did not read
the skills and invented texture ids. omp (`kilo/kilo-auto/free`, its own MCP client) also built a model from the skills, and did so
again on the final code (a stool, first script accepted, both approvals left to a person). The owner
accepted omp as enough for "any agent". Not tried: Claude Code, Codex and opencode. Not proven: a
Poly Haven download.
