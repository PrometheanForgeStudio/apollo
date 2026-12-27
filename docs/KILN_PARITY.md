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
  it is an opt-in download behind that licence (2026-12-26).

## Where it stands (`main`, 2026-12-26)

"How checked": **test** = automated test, **browser** = seen in Chrome, **agent** = used by omp
(`kilo/kilo-auto/free`) through MCP, **none** = built and not run.

### Features

| Kiln feature | Apollo | How checked |
|---|---|---|
| Open a project's models; import GLB, glTF, FBX, OBJ, STL, blend; several files together | ported | test |
| Import by drag and drop | ported | none |
| Viewer: shading, faces, wire, grid, size, views, backgrounds, keys, command palette | ported | browser |
| Animation scrubber and speed; finish swatches | ported | browser |
| Present mode, details panel, compare deltas, make this the newest | ported | none |
| Pinned notes with object, material and close-up; numbered pins | ported | browser, agent |
| History feed; after picture from a note's view (on a button) | ported | none |
| Agent reads the selection and drives the page (8 tools) | ported | agent: open, view, shading, picture; test for the rest |
| Separate conversation per model; pins that follow bones | ported: one assistant chat per asset and user; a pin stays with its bone or mesh | test; headless Chrome on a two-bone test model. No reply from a model in such a chat; a pin on a changed version not tried |
| Checks: triangles, size, ground, textures, compression, usual height, licences | ported, as warnings | test; validation list in browser |
| Fix button on a finding | ported | none; the fix scripts have not run in Blender |
| Fidelity, UV and print checks with their options | ported | print: browser, agent |
| glTF validator | ported: Khronos validator, downloaded from Models & tools | none; the download has not been tried |
| Outputs: web, game, AR, print, per part, LODs, .blend, zip with a sheet | ported | test, browser |
| USDZ checked for AR Quick Look | ported: usd-core from Models & tools. Shader property types are not checked, because its packages carry no shader definitions | run on one Blender export; the install from the page not tried |
| Phone preview with finish picker | ported | test; none on a phone |
| Finishes: colour, roughness, metallic; kept through changes | ported | test, browser, agent |
| Variations, batches, create form, tags, sorting | ported | variations: agent; batch and form pages: browser, no batch run |
| Time and cost estimate | time from Apollo's past runs; cost as what past asset chats cost, shown from 3 priced chats | time: none; cost: test only, no priced chat yet |
| Marketplaces, Poly Haven | ported | no keyed download |
| Live view while building | the open Blender itself; scripts show on the asset's page | none on screen |
| Auto-rig, preset motions, quadrupeds, bind rigid parts, motion check | ported, scripts now in Apollo | test and small rigs; no real auto-rig on a character |
| Text-to-motion (UniMate, non-commercial) | ported behind a licence a person approves | fake only; not installed; no Windows |
| Work in the person's own open Blender | agents, through Blender MCP (ADR 0010) | install, opening Blender and a call through the server; no agent build yet |
| Unattended batch without approvals | not ported (ADR 0008) | |

### Skill files

Kiln's SKILL.md and 27 references are about 7,900 lines; Apollo's skills are about 4,000. Each file was compared line by line and missing substance restored; command lines, installation and
what only concerns Claude Code were left out. Python snippets were run in headless Blender 5.3 on small
models, which shows they run and not that their results are good. omp read create-asset and
animate-asset; no agent has followed every file.

| Kiln file | Apollo | State |
|---|---|---|
| SKILL.md | the five SKILL.md files | ported without setup and command routing |
| cli-tools and validator | gltf check | the Khronos validator is its JavaScript build |
| ai-generation | create-asset/ai-generation | ported without provider code |
| animation | animate-asset/animation, change-asset/animation-props | ported |
| batch-mode | finish-asset/batch | partly: approvals stay per script |
| blender-mcp | change-asset/blender-mcp | ported; agents bring work back by import |
| characters | animate-asset/characters | ported; paid and manual tools only mentioned |
| cli-tools | finish-asset/optimize | partly: meshopt, KTX2 and validation are exports and checks; the web copy resizes textures and writes identical ones once; no other gltf-transform commands |
| commands | change-asset, review-asset, finish-asset | ported as tool uses |
| export-targets | finish-asset/export | ported without exporter settings |
| log-format | create-asset/log | ported |
| naming-conventions | create-asset/naming | ported |
| photo-projection | finish-asset/photo-projection | ported without most benchmarks |
| pipeline-brief | create-asset/brief | ported |
| pipeline-import-cleanup | change-asset/import-cleanup | ported |
| pipeline-optimize-export | finish-asset/optimize | ported |
| pipeline-rig-animate | animate-asset/rig-pipeline | ported |
| pipeline-source | create-asset/SKILL, sourcing | ported |
| print | create-asset/print-modelling, finish-asset/print | ported |
| reference-fidelity | create-asset/reference-fidelity | ported; pixel reading is `view_reference` with a crop, or needs a harness that runs programs |
| review-rounds | review-asset | ported; each round needs an approval |
| setup, setup-install | none | left out: Models & tools installs |
| sourcing-strategy | create-asset/sourcing | ported |
| studio | change-asset, finish-asset | partly: only what an agent uses |
| texturing-strategy | finish-asset/texturing | ported |
| topology-rules, uv-materials, validation-checklist | create-asset, review-asset | ported |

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

All seven phases are built. For phase 7 the owner accepted an omp run as proof (below).

Ported: the viewer and workspace, pinned notes with screenshots, create and change by approved
script (also rigged characters), skills for any agent, review renders, UV, print and fidelity
checks, GLB/FBX/USDZ/STL/3MF downloads, flattening and the fit test, LODs, a compressed web copy, finishes, duplicates as
variations, photo projection, Poly Haven textures and models, adding project files.

Added after the first port (branch `feat/kiln-phone-market`):

| Kiln | In Apollo | How far it is proven |
|---|---|---|
| Blender live view | `common.live()` in a change script shows the model on the asset's page | a real run showed three states |
| AR on a phone by QR code | "View on a phone": a second server on the local network, one link, 15 minutes | page and files fetched on this computer, QR codes read by Apple's detector. **No phone tried.** A finish picker was added later |
| Sketchfab and Poly Pizza | "From a marketplace", `search_market`, `get_market_model`; a person approves each download | Sketchfab search and listing are live. **No download with a key; Poly Pizza never called** |
| AI generation through HuggingFace | remote providers `hf-flux` (FLUX.1-schnell) and `hf-trellis` (TRELLIS), opted in per run | FLUX ran live. **TRELLIS never finished**: the anonymous quota was used up |

TRELLIS.2, Kiln's first choice, is not used: its Space reserves 240 s of GPU per call and an
anonymous user has 120 s a day.

What is still not ported is in the tables under "Where it stands".

Proven once (2026-12-26): a fresh Claude sub-agent, given only the MCP server, read the skills,
built a crate, reviewed the renders, fixed the lid and left every approval to the person. A script
read and approved them in its place. `qwen3:8b` on Ollama called the create tools but did not read
the skills and invented texture ids. omp (`kilo/kilo-auto/free`, its own MCP client) also built a model from the skills, and did so
again on the final code (a stool, first script accepted, both approvals left to a person). The owner
accepted omp as enough for "any agent". Not tried: Claude Code, Codex and opencode. Not proven: a
Poly Haven download.
