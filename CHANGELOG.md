# Changelog

## Unreleased: a standard for plugin repositories

- Plugins keep their code in `server/` and `web/`. Apollo installs hephaestus v0.2.0 and muse v0.7.0
  on its first start after this update, which needs the network once and a restart.
- `muse_studio` is now `muse_server`. Your own code that imports it changes with it.

## Unreleased: actions, skills with a form

- Ask the assistant to make an action from a skill: you approve it, and it is on Quick tasks as a
  form with text fields and file pickers. Making an asset from it runs one agent step that reads the
  skill.
- An action is an ordinary project workflow (`action-<name>`), so it opens in the editor, chains
  with other nodes and runs from the chat like any other.

## Unreleased: one skill per job

- Settings → Catalog: tag skills with the jobs they do (by hand, or from a model's proposal) and,
  where two share a job, choose the one agents are shown, for everything or for one project.
- "Compare" has a model report where the skills of one job contradict each other.

## Unreleased: pixel art drawn by scripts

- [pixel-engine](https://github.com/2080online/pixel-engine) is a download on Models & tools
  (muse v0.6.0). While installed, agents have its tools, confined to `apollo/incoming/` (ADR 0015).
- A "Draw pixel art with a script" workflow node, and two workflows: from a script, and by an agent.

## Unreleased: Files and Reviews come from muse

- The Files and Reviews pages and their sidebar entries are part of the muse plugin (v0.5.0). They
  look the same.
- Fixed: after a Blender step, the app could take muse for changed, so that its pages went away and it
  did not load at the next start.

## Unreleased: plugins add their own menu entries

- The Runs entry in the sidebar now comes from the muse plugin (v0.4.0). It looks the same.
- A plugin's menu entry can join the Activity group and title its page.

## Unreleased: the Runs page comes from muse

- The Runs page is now part of the muse plugin (v0.2.0). It looks the same.

## Unreleased: muse is a plugin

- Media, 3D and the studio's server side are no longer part of this repository. Apollo installs
  [muse](https://github.com/PrometheanForgeStudio/muse) v0.1.0, and hephaestus v0.1.1, on its first
  start after this update, which needs the network once.
- Working from a checkout: `scripts/engine.py` is now `python3 scripts/plugins.py`.

## Unreleased: the engine is a plugin

- The engine is no longer part of this repository. Apollo installs
  [hephaestus](https://github.com/PrometheanForgeStudio/hephaestus) v0.1.0 on its first start after
  this update, which needs the network once. A container image carries a copy and starts without it.
- Working from a checkout: run `python3 scripts/engine.py` before tests or the command line.

## Unreleased: Blender MCP, for skills that need it

- The official Blender Lab MCP server is back on the Downloads tab. Apollo's assistant and the
  agents it runs get it only while a switched-on skill names its tools in `allowed-tools`, with
  `open_blender` to start Blender. Its code runs without approval or sandbox (ADR 0014).
  `run_build_script` stays the default.

## Unreleased: UniRig, a second auto-rig for NVIDIA cards (unproven)

- `provider.rig=unirig` wherever `skintokens` works, with the same bone names, motions and engine
  export. SkinTokens stays the default. Download it on Models & tools: Linux with an NVIDIA card,
  8 GB. It has not been run on an NVIDIA card yet; the licence of its training data is unchecked.

## Unreleased: catalogs for skills, MCP servers and plugins

- Catalogs (Settings → Catalog, `apollo catalog`): skills, MCP servers and agent plugins added from
  a Git address or folder, updated daily with a model's review of what changed.
- The game-development and asset skills are no longer bundled: add them in Settings → Catalog.
  Apollo keeps `apollo-assets`, `build-game`, `design-game` and `lead-team`.
- Roles and the `agent.run` node can name skills to read first.


## Unreleased: a rebuilt model no longer has stray open edges

- Reducing a rebuilt mesh could fold a tiny loose piece flat and leave single triangles hanging.
  They are now removed.

## Unreleased: skills grouped by where they came from

- Apollo's skills are in `apollo/`, `blender-kiln/` and `gamedev/` under
  `packages/pipeline/skills/`. Their names and what agents see are unchanged.

## Unreleased: the asset library is part of the studio package

- The asset library, reviews, notes, files and preview are in `packages/studio-server`. Nothing
  changes in the app or its files.

## Unreleased: the production studio is its own package

- Projects, the task board, the team, the autopilot and agent-drawn pages are in
  `packages/studio-server`. Nothing changes in the app or its files.

## Unreleased: the engine's server side is its own package

- Runs, workflows and providers are served by `packages/engine-server`. Routes, the API schema and
  data are unchanged.

## Unreleased: the server on the template's packages

- The server's shared code is the template's three packages, `platform`, `assistant` and
  `automation`, in `apps/server/packages`. Routes, settings and data are unchanged.

## Unreleased: restructure, phases 0 to 2

- Tests hold the node types and commands, and list the imports that cross the planned project
  boundaries (ADR 0013). The engine no longer depends on the rest of the pipeline.
- The pipeline code is now in three packages: `hephaestus` (engine), `muse` (shared) and
  `apollo_games`. `python -m tools` commands and old module names still work. Cached stage results
  are not reused once after updating, as after any change to the pipeline's code.
- Each model has its own folder in `muse/models/`; the engine, `muse` and the app each have their own
  tests, and CI runs all three.
- `.usdz` files already in a project are now offered for import.

## Unreleased: clearer names and licence notices

- The Labs page is now Quick tasks, at `/quick-tasks/`, and several guided templates have new titles.
- Added the licence notices for the shadcn/ui components, the Real-ESRGAN network and the Draco decoder.

## Unreleased: Direct3D-V3

### Added

- `mesh.refine`: adds detail to a mesh from a picture of it (Direct3D-V3; Linux with an NVIDIA card,
  CUDA 13). Optional painting, behind its own licence approval. Never run by Apollo.
- `mesh.coarse` (VecShape) and `image.draw-normal-map` (Qwen-Image 2.1 Turbo), each off until its
  licence is approved, and the template "Model from a picture (Direct3D-V3)".

## Unreleased: lists, Labs and the video model nodes

### Added

- A node runs once for each item of a list: drag a list into an input for one thing. A chip on the
  wire takes all of them or one.
- Comment cards on the canvas, with replies and resolve.
- Favourite and recently added nodes in the add menu and the wheel.
- A Labs page: the guided templates as one-task screens, usable on a phone.
- A Blender add-on (`packages/pipeline/tools/blender_addon/apollo_assets.py`) that imports a
  game's Apollo models.
- `image.page` takes several balloons or boxes in a panel (parted by `|`), placed with `@top-left`,
  `@bottom` and the like.
- The surface-maps template also gives a model a normal map, worked out from its paint.
- Lists: `list.make`, `list.join` and `list.split` carry any number of files down one wire:
  pictures, text, sounds or models.
- Speech (Apple Silicon): `audio.speak`, `audio.clone`, `audio.transcribe`, `audio.separate`.
- Sound: `audio.change-voice` (Seed-VC, GPL-3.0, run as a separate program) and `audio.repaint`
  (ACE-Step).
- Pictures: `image.depth` (depth and normals), `image.pose`, `image.estimate-material` (albedo,
  roughness, metalness), `image.layers`, `image.camera-views` (four angles of an object).
- Sound tags such as `[laugh]`, `[sigh]` and `[cough]` in the text of `audio.clone`.
- Models: `mesh.split-parts` takes a model apart into numbered parts (SAM 2 on rendered views).
- Models: `mesh.origin` takes a point of the model's box, typed or given by a wire.
- Video: `video.generate`, `video.restyle`, `video.extend`, `video.between` (the movement between
  key pictures) and `video.swap` (Wan 2.1 VACE, a 19 GB download), `video.cut`, `video.crop`, `video.join` (with a cut list), `video.frames` and
  `video.from-frames` (FFmpeg).
- `mesh.name-parts`, and the template "Name a model's parts".
- What the plan had deferred or skipped: `video.sprites`, `video.pick-frame`, `video.resize`,
  `video.match-colour`, `list.numbered`, `list.pick`, `image.page`, `image.lighting-sphere`,
  `text.shots`, `text.profile`, and templates for a safety check, an advert, a comic page, a
  printable figure and finding pictures by description.
- `mesh.project-views` no longer paints surfaces that a camera cannot see.
- `export.interactive`: a web page that shows a model, with its parts, and plays its animations.
- `image.page` draws speech balloons and speed lines, and saves a PDF, the art and the lettering.
- `image.join-ends`: makes the two ends of a panorama meet (LaMa).
- `video.remove-background`: a see-through WebM, or the subject on a plain colour.
- `video.track`: follows one thing through a video (SAM 2.1) and gives its mask and it cut out.
- `mesh.orbit`: pictures of a model all the way round, ready for `video.from-frames`.
- `mesh.project-views` can lay roughness or metalness instead of colour (`map`); template "Surface
  maps for a painted model".
- `video.lipsync` (MuseTalk 1.5), from a video or a picture, and `image.refine-face` /
  `video.refine-faces` (GFPGAN). New downloads: Faces and Lipsync. Template "Smooth a drawn
  animation". The AI environment's packages now include `accelerate`.
- `mesh.run-script`: runs a script given by a wire, only in the macOS sandbox. "Blender scene" uses it.
- Motion: `rig.motion-from-video`, `rig.motion-from-text` (Kimodo); videos import as `file.video`.
- Templates: "Text to panorama", "Four camera angles of an object", "Plan and make a song", "Drawn walk cycle" and "Set the origin by description".
- Downloads on Models & tools: Speech, Vision, Material maps, Layers, Camera angles, the 360
  panorama LoRA, Text to motion, Voice changer.

### Fixed

- An agent step whose agent fails part way now fails, instead of passing the error text on as its
  answer.
- "Photo to modular kit" draws each piece from a description; it drew the whole building five times.
- "Retexture a model" repaints each side from its own picture; every side came out as the front.
- `rig.apply-motion` allows for arms and legs that rest at another angle than the motion's: an
  A-pose character no longer folds its arms behind its back under a T-pose motion.

## Unreleased: the nodes that need no model

### Added

- Documents: `file.document` and `document.read` (PDF, Markdown, text) give the text, a page, a
  sheet of pages and up to eight embedded pictures. PDFs need the **PDF reader** component (pypdfium2; about 80 MB on disk).
- Pictures: `image.split-sheet`, `image.keep-subject`, `image.metadata`, `mask.draw`; `image.edit`
  takes up to three more pictures; EXR pictures import as PNG.
- Models: `mesh.render`, `mesh.bake`, `mesh.attach`, `mesh.relief`; `mesh.watertight` can keep
  textures; USDZ imports from the command line.
- Rigs: `file.motion`, `rig.apply-motion`, `rig.check-pose`, and `rig.sprite-frames` (an animation
  as sprite frames).
- `image.to-svg` traces a picture into shapes; `mesh.project-views` paints a model from pictures
  of its sides.
- Audio: `audio.edit` (cut, join, fade). Output: `export.file`.
- Guided templates: art guide to picture, game icon, material, widen a picture, Roblox accessory,
  Blender scene, modular kit, retexture a model.

## Unreleased: no lost workflow saves

### Fixed

- Saving a workflow no longer writes over a change made elsewhere since it was opened, by a person
  or an agent. The editor asks which to keep.

### Changed

- `PUT` over a saved workflow needs the `revision` that `GET` gave, and answers 409 otherwise.

## Unreleased: inpaint, LoRA, ControlNet, area, latent and upscale nodes

### Added

- `VAEEncodeForInpaint`, `SetLatentNoiseMask`, `ConditioningCombine`, `ConditioningSetArea`,
  `LatentUpscale`, `LatentUpscaleBy`, `UpscaleModelLoader` (Real-ESRGAN x4) and
  `ImageUpscaleWithModel`.
- `LoraLoader`, `LoraLoaderModelOnly`, `ControlNetLoader`, `ControlNetApplyAdvanced` and the `lcm`
  sampler.
- Starting points that redraw part of a picture, draw a larger picture in two passes, draw in four
  steps, and make a picture from your drawing.
- The LCM LoRA and the scribble ControlNet for Stable Diffusion 1.5 on the Downloads tab.

### Fixed

- On a Mac, sampling above 512x512 could take over ten times longer than it should.

## Unreleased: guided template frames

### Fixed

- The agent step's card no longer runs past the bottom of its frame in the guided templates.

## Unreleased: shaped answers from the agent step

### Added

- A workflow's agent step can answer with one of your choices, or with JSON that matches a schema
  (`answer`, `choices`, `schema`). A reply that does not fit is asked for once more, then the step
  fails.

## Unreleased: agent steps that wait

### Fixed

- A workflow's agent step that waits for your approval or answer says so on its node and in the
  asset's stages, with a link to its chat. If it then fails or times out, the error says it was
  waiting.

## Unreleased: guided template fixes

### Fixed

- "Prompt to animated character" makes a character 1.8 m tall; it kept the size of the raw model.
- The note of "Test art directions" says its agent needs a model that can see pictures.

## Unreleased: guided templates

### Added

- Four starting points in numbered, framed steps with a "Start here" note: a prompt to a game asset,
  a sketch to a 3D asset, a picture in ten art directions, and a prompt to an animated character.
  They use an agent from Settings, AI, and run from the app.
- A node that joins texts made during a run (`text.join`).

## Unreleased: the workflow editor

### Changed

- A node's title, settings, provider and gate are edited on the node; the side panel is gone. Mute,
  bypass, duplicate, unpack and delete are in the node's menu, and each setting's port is beside it.
- The canvas is the full width of the page.

### Added

- A wheel of nodes on right-click and where a connection is let go on the empty canvas.
- A minimap, snap to grid, moving or removing a connection by dragging its end, and a duplicate action.

## Unreleased: picture steps in a plain install

### Fixed

- Picture nodes such as `SaveImage` reported "not installed" unless Pillow happened to be in the
  server's Python. The server now depends on Pillow.

## Unreleased: loading and sampling nodes

### Added

- Text to picture, node by node, on this machine: `CheckpointLoaderSimple`, `CLIPSetLastLayer`,
  `CLIPTextEncode`, `ConditioningZeroOut`, `EmptyLatentImage`, `KSampler`, `VAEEncode` and
  `VAEDecode`, for Stable Diffusion 1.x checkpoints, on `diffusers`.
- Starting points that draw a picture from text, and redraw one of yours.
- `diffusers` in the AI Python packages, and the Stable Diffusion 1.5 settings on the Downloads tab.

## Unreleased: mesh nodes

### Added

- Workflow nodes to set a model's origin, turn its front, level it, scale it to a size, close its
  holes, make new UVs, take and apply texture maps, and save it as FBX, STL or USDZ.

## Unreleased: picture nodes

### Added

- Workflow nodes for pictures that need no model: join, crop and paste by numbers; split and combine
  channels and transparency (packed maps); rectangle, ellipse and brightness masks; filters; text as
  a picture; normal maps (convert, and from height); GIFs; and saving in other formats.
- **Upscale 4x** (Real-ESRGAN) and **Edit a picture** (FLUX.2 Klein) workflow nodes.
- **Resize** also does bilinear and bicubic. GIF files can be brought in.

## Unreleased: basic picture, mask and value nodes

### Added

- 13 picture and mask nodes under their ComfyUI names, such as `ImageScale`,
  `ImagePadForOutpaint` and `ImageCompositeMasked`. No model needed.
- Value nodes (numbers, text, on/off, joining, replacing and arithmetic) that can be connected to
  any setting of another node.
- A starting point that widens a picture's canvas with one number.

## Unreleased: agent node

### Added

- Workflow node **Run an agent**: a prompt and instructions written or wired in, context from other
  nodes, a choice of model or agent, and its reply and files as outputs.
- Workflow node **Text**, and text outputs can be wired into prompt settings.

## Unreleased: the agent knows what is on screen

### Added

- The assistant panel is told which workflow is open in the editor (unsaved edits are saved first),
  or which page is open, which can be taken off.
- `@` in a message names a workflow or an asset.
- The assistant can list, read, change, save and run workflows. Changing, saving and running ask
  first.

### Fixed

- An open asset workflow takes what is saved from outside, and another workflow opened in the same
  tab no longer shows the one before.

## Unreleased: drawings from SVG

### Added

- Workflow nodes **Draw from SVG**, **Check the drawing** and **Package the drawing**, and the
  starting point **Sprite drawn as SVG**: the SVG is kept in the version, Godot renders its picture,
  and both are packaged under the asset's name. No model and no download; needs Godot.

## Unreleased: run your ComfyUI workflows

### Added

- A **Run a ComfyUI workflow** node (`comfy.run`): a workflow exported from ComfyUI takes a prompt,
  seed, pictures and settings, and its picture becomes a version. A person approves each workflow
  on the Workflows page first.

### Changed

- It replaces the old `comfyui` provider and its built-in template, which could not work.

## Unreleased: engine fixes

### Fixed

- pygame: tests no longer need `tests/__init__.py`, the simulation can import the game's modules, and
  a game without its own `.venv` isn't run on Apollo's Python.
- Bevy: an export is where Apollo says it is, and keeps what was compiled for the next one.

## Unreleased: game picture nodes

### Added

- 19 workflow nodes that need no model: palettes and colour swaps, background keying, reading true
  pixels, outlines, trimming and resizing, sprite sheets and turns, repeating and edge tiles, and
  masks with crop and put back.
- Starting points for them: clean up a sprite, turn a top-down sprite, redraw with a palette, edge
  tiles of a terrain, and make a picture repeat.

## Unreleased: skills and tools loaded on demand

### Added

- Skills for Godot, Unity, Unreal and web games, game design, art, audio, genres and publishing, 80
  from awesome-gamedev-agent-skills (Apache-2.0). A project lists only its engine's skills and the
  general ones; they come by name, and `list_skills` with `about` finds the ones for a task.
- `/api/mcp?load=on_demand`: an MCP client gets a few tools, `find_tools` and `use_tool`.

- **More engines**: Apollo detects Bevy, Ebitengine, pygame, LÖVE, Defold and Roblox (Rojo) games
  and runs their tests, simulations and exports where their own tools can (see the `build-game`
  skill). It can't show or play them, and runs them without a sandbox. Web games made with Phaser or
  PixiJS are detected too.

### Changed

- The assistant starts with 10 studio tools and searches for the rest, and for the tools of
  integrations, when a task needs them. Specialist helpers still get their whole set at once.

## Unreleased: workflow editor

### Added

- Mute or bypass a node (**This node**, or Ctrl/⌘+M and Ctrl/⌘+B).
- Notes, reroutes and groups (Ctrl/⌘+G) on the canvas.
- **Subgraphs**: make one of the selected nodes, open it, choose what it shows, use it again, or
  unpack it.
- **Settings on nodes**, a **Random seed** button, and one input shared by several settings.
- Drop a workflow file onto the canvas to open it, or a picture, sound or model to read it.
- Nodes for PAGAN pixel art, SEGAN sounds, padding a picture into an atlas and reporting on a picture.

## Unreleased: smaller modules

### Fixed

- `apollo asset inspect <file>` failed with `UnboundLocalError` instead of reading the file.
- `apollo qa run` exited without running anything.
- `apollo test unit`, `integration` and `gameplay` stopped with `name 'REPO_ROOT' is not defined`.
- The Unreal gameplay tests ran twice for one `test gameplay`.
- A run of a web, Unity or Unreal game that failed to start or to write its file blamed Godot.

## Unreleased: custom nodes

### Added

- **Node packs**: your own nodes, written in Python, in `~/apollo/nodes/` or a project's
  `apollo/nodes/`. Each pack is approved on the **Workflows** page before it runs, and again after
  any change.

## Unreleased: results on workflow nodes

### Added

- Workflow nodes list every file they made, and a check's error and warning counts.
- The asset page's workflow view shows each finished stage's pictures and sounds.

### Fixed

- A workflow opened from an asset's version shows that version's results, thumbnail included.

## Unreleased: batch runs and more on the workflow canvas

### Added

- **Batch run**: one run of a saved workflow per row of a table, each on a new asset.
- **Run up to here** on a node.
- The node a run is at shows its progress, the end of its log and **Stop**.
- **Ask Apollo** opens the assistant beside the editor. A change it saves to the workflow is loaded,
  and undo takes it back.
- **Export** downloads the workflow file.

### Fixed

- Nodes of an exported pipeline are far enough apart not to touch.

## Unreleased: new assets start from a workflow

### Changed

- New asset starts from a workflow (a template or one of the project's), in place of the pipeline
  form. The run opens in the workflow editor.
- An asset's workflow is saved with the asset and is not listed under Workflows. **Save as standard
  workflow** adds a copy there, without the asset's files, versions, description and seeds.
- **Edit workflow** on an asset no longer adds a workflow to the project.
- Not on the new-asset page any more: how long earlier runs of a pipeline took.

## Unreleased: build scripts as workflow nodes

### Changed

- A model made by an agent's build scripts now opens in the workflow editor with one node for each
  script, where it can be changed. Before, its graph started at the imported file.
- A build step run from a workflow waits for a person, who reads the script before approving it.

## Unreleased: runs on the workflow canvas

### Added

- The workflow editor shows the last run on its nodes: status, pictures, sounds and models, and
  approve or reject at a gate. Pick the asset above the canvas.

### Changed

- Running a workflow now stays in the editor. "Open asset" goes to the version.
- Nodes are coloured by what they make, and the controls float at the foot of the canvas, with
  select, pan and zoom.

## Unreleased: import searches subfolders

### Changed

- **Import assets** now finds assets at any depth in the chosen folder, not only directly inside it.
  Hidden folders are left out.

## Unreleased: task order on the board

### Added

- A new task on the board can be given the tasks it waits for.
- An agent that adds a task now has to give its priority and the tasks it depends on, which may be
  none. Tasks already on the list are not changed.

### Changed

- Each column of the board shows high priority first, then medium, low and none.

## Unreleased: marketplace downloads cannot read other files

### Security

- A downloaded `.glb` could name a file elsewhere on the computer, and Blender put its contents into
  the asset. Only `.gltf` downloads were checked. Both are now, and such a download is refused.
  Models downloaded before this are not checked again.
## Unreleased: every built-in as a starting point

### Added

- A new workflow can also start from `animate-3d`, `change-3d`, `create-3d` or `finishes-3d`, so
  every built-in is offered. The version, script, finishes and motions are asked for at each run.

### Changed

- The run dialog has a field of several lines for an input that needs one, such as a script or a
  description.

## Unreleased: script nodes in the workflow editor

### Fixed

- The nodes that run a script or download a model showed their approval as none, although they
  always wait for a person.
- The editor offered a second script or marketplace node, which no workflow can hold.

## Unreleased: marketplace workflow nodes

### Added

- Workflow nodes for `market-3d`, which completes the built-ins: `workflow export` writes every one
  of them. A download always waits for a person, who sees the listing first.
- A new workflow can start from `market-3d`. The model id is asked for at each run.

## Unreleased: change workflow nodes

### Added

- Workflow nodes for `change-3d`, `create-3d`, `copy-3d`, `finishes-3d`, and the spot fixes and
  skins of props and characters. `workflow export` writes each of them.
- A script in a workflow always waits for a person, under the same names as the built-in pipelines.
- A run from the web copies a model only from inside the project.
- A new workflow can start from `copy-3d`.

### Fixed

- The editor gives a script a field of several lines, as it does the other settings that need one.
- A skin of a character with `web_copy=yes` failed at packaging. The web copy is now made, of the
  repainted model.

## Unreleased: workflow editor line breaks, four-legged rigs

### Fixed

- The workflow editor showed a setting of several lines in a one-line field, so that clicking into it
  and out again joined the lines. Such settings have a field that keeps them, and a field left
  untouched changes nothing.
- A four-legged version made by a workflow that took `body` from an input, or that animated another
  version, is refused for humanoid animation.

## Unreleased: character workflow nodes

### Added

- Workflow nodes for `character-3d` and `animate-3d`: from a file, a picture or an earlier version,
  hero face, grafting again, joint moves, rigging, preset, gait and text motions. `workflow export`
  writes them. Spot fixes and skins are not nodes yet.
- A new workflow can start from `character-3d`.

### Changed

- A character's web copy is packaged by its connection to the package step.
- Animating a four-legged rig that a workflow made as a humanoid is refused, as for a built-in one.

## Unreleased: props workflow nodes

### Added

- Workflow nodes for `prop-3d`'s sources and picture options, `prop-3d-from-brief` and
  `prop-sheet-3d`. `workflow export` writes each of them as a workflow. Spot fixes and skins are not
  nodes yet.
- A new workflow can start from `prop-3d-from-brief` or `prop-sheet-3d`.
- A run from the web refuses an add-on's inputs and a Kiln source file, which could name any file.

### Changed

- `engine.export` packages the levels of detail and web copies connected to it.
- The concept drawing of `prop-3d-from-brief` has the same 30 minute limit as other drawing steps.

## Unreleased: workflow editor

### Added

- A **Workflows** page: a project's workflows, started empty or from a built-in, edited on a canvas,
  saved, and run on an asset.
- **Undo** and **Redo** for changes to the graph, on ⌘Z and ⇧⌘Z (Ctrl) and the toolbar.
- `workflow types` and `workflow validate`.

## Unreleased: 2D and audio workflow nodes

### Added

- Workflow nodes for every step of `sprite-2d`, `tileset-2d`, `texture-pbr`, `music` and `sfx`.
  `workflow export` writes each of them as a workflow.

### Changed

- The check and package steps of these pipelines follow their connections, so the Workflow tab draws
  them. An audio version made before this is run again from its check, not from packaging.

## Unreleased: run a workflow's nodes from the asset page

### Added

- A node of a workflow version has a menu: **Run this node again**, **Run up to here** and
  **Clear its cache**. Each run is a new version.
- `asset forget <id> <stage>` and `asset run --files-under <folder>`.

### Security

- A workflow run or resumed from the web imports files only from inside the project. Model formats
  that can name other files (`.gltf`, `.obj`, `.fbx`, `.blend`, `.stl`) are left to the command line.

## Unreleased: workflow inputs

### Added

- A workflow can declare `inputs`, such as a file or a prompt, that each run gives with `--param`.
  `workflow export` makes the file of `prop-3d` one. A licence declared for a file does not carry
  to another file given in its place.

## Unreleased: workflow export crash

### Fixed

- `workflow export` of `prop-sheet-3d`, `sprite-2d`, `tileset-2d`, `texture-pbr`, `music` and `sfx`
  crashed with `KeyError: 'main'`. It now says which stages have no node type yet.

## Unreleased: decide a gate on its node

### Added

- A node waiting for a person on the Workflow tab has **Approve** and **Reject**, with the pictures
  being decided on. A change script, a download's licence and an assistant's run request are read
  in **Stages** first.

## Unreleased: typed connections

### Changed

- The Workflow tab names each node's ports and colours each connection by what it carries: mesh,
  picture, report, data or sound. A result nothing takes is a hollow port, and packaging is joined
  to the file it packs.

## Unreleased: Stages and Workflow tabs

### Changed

- The asset page has **Stages** and **Workflow** tabs. Workflow draws the version's graph at full
  width, in place of the **Canvas** button and its dialog. Read only.
- A stage copied from an earlier version says which, in both tabs.

## Unreleased: workflow caching

### Added

- A workflow run reuses a node's outputs from an earlier version of the asset when its tool,
  settings and inputs are the same. Approvals and licence records go with them.
- `asset run --until <node>`, `--node <node>` and `--no-cache`.

### Changed

- A workflow run without a seed keeps the seed of the workflow's last version.

## Unreleased: workflow files

### Added

- `apollo.workflow/1`: a pipeline written as a JSON graph. `python -m tools workflow check`,
  `workflow export` (the graph a built-in pipeline builds) and `asset run --workflow`. A version
  keeps its workflow, so it resumes and runs from a stage without the file. Command line only.

## Unreleased: mobile target

### Added

- A `mobile` target. Validation warns over 5,000 triangles or 1024 px textures, and the Validation
  tab says whether the asset is within its `mobile` or `web` limits. Advice only. The limits are
  starting figures; nothing was measured on a phone.

## Unreleased: run again from a stage

### Added

- **Run again from here** on a stage of an asset (`asset run --from-version --from-stage`): a new
  version copies the stages before it, with their licence records and approvals, and runs the rest.
  A changed file or setting of a kept stage refuses the run. The triangle budget can be changed when
  no kept stage used it.

## Unreleased: check the cut-out first

### Added

- `approve_cutout` (**Check the cut-out first**, off by default) on the prop, character and prop
  sheet pipelines: a run from a picture waits for approval of the background removal before the
  mesh is made. It needs BiRefNet. A back or side picture's cut-out has no gate of its own.

## Unreleased: stage times in the plan

### Added

- The new-asset form's plan shows how long each stage usually takes in this project's library.
  A stage that never ran here, or takes under a second, shows nothing.

## Unreleased: pipeline canvas

### Added

- A **Canvas** button on an asset's Stages card draws the version's pipeline as a graph
  ([React Flow](https://reactflow.dev), MIT). Read only: gates are decided in the list.

## Unreleased: triangle budget from the detail tier

### Changed

- The triangle budget of `prop-3d`, `prop-3d-from-brief`, `prop-sheet-3d` and `character-3d` starts
  empty. Empty takes the top of the asset's (or the project's) detail tier range; with no tier it is
  20,000 (5,000 per prop on a sheet) as before. A typed number wins.

## Unreleased: time estimate

### Fixed

- "How long it took before" now adds up the stages' own time of finished versions in the project's
  library. It stopped at a pipeline's first approval before, leaving out the stages after it.

## Unreleased: translations improved

### Added

- French, German, Spanish, Portuguese-Portugal, Italian, Dutch, Polish, Russian,
  Portuguese-Brazil, Ukrainian, Turkish, Japanese, Korean, Simplified Chinese, Traditional
  Chinese, Hindi, Indonesian, Vietnamese, Swedish, Czech and Romanian (`fr.json`, `de.json`,
  `es.json`, `pt-PT.json`, `it.json`, `nl.json`, `pl.json`, `ru.json`, `pt-BR.json`, `uk.json`,
  `tr.json`, `ja.json`, `ko.json`, `zh-CN.json`, `zh-TW.json`, `hi.json`, `id.json`, `vi.json`,
  `sv.json`, `cs.json`, `ro.json`) translations of the app's 982 strings in
  `apps/web/app-locales/`, registered in `apps/web/app-locales/index.ts`. All 21 app languages
  are now translated; previously every app string was English-only; missing strings fell back
  to English silently. The 97 app strings added to `en.json` after that (task board and automatic
  tasks) are translated too.

## Unreleased: the folder dialog keeps a typed path

### Fixed

- Choosing a folder: a path typed while the dialog was still loading could be appended to the
  home folder's path. The path box now waits for the first listing.
## Unreleased: tasks that start themselves, with a review

### Added

- A switch on the task list, per game and off by default: ready tasks get their branch and a chat
  and an agent builds them, one at a time. A second agent, the new Reviewer role, reads each change
  and sends it back at most twice. What it approves waits for you to read and merge.
## Unreleased: user guide

- `docs/USER_GUIDE.md`: every screen with a picture and what it does. The README's page list is
  brought up to date.

## Unreleased: a board for the tasks

### Added

- **Board** page: the game's tasks as Backlog, In progress, Agent running, Review and Done. Drag
  to move, or onto Agent running to start an agent on the task's branch.
- A task's panel edits its title, description, role, dependencies and criteria, shows its notes
  from play and its agent's latest tool calls, and sends the agent another message.
- Tasks can have a priority, a person, subtasks and linked assets. Agents can set them too.

## Unreleased: browser tests of the whole app

### Added

- `pnpm test:e2e`: Playwright tests in `apps/web/e2e/` that run the built app against a real
  server, including making a game from an empty folder to a played export. Agents, and Godot in
  most specs, are stand-ins; `docs/TESTING.md` says what that leaves unproven. CI runs them.

### Fixed

- "Make it with the assistant" and the other links that hand the chat a request left the message
  box empty until the page was reloaded.

## Unreleased: the team is on by default

### Changed

- The assistant leads the specialists without being switched on. The setting is now called Team
  (was Helpers) and its help says what it does. Saved AI settings keep their own value.

## Unreleased: one scroll in the chat

### Changed

- Thoughts, tool output, commands, plans, test results and custom code show in full, with long
  lines wrapped. Only the thread scrolls; blocks still collapse.
- The chat is wider on the Assistant page, next to the canvas and in the side panel.

## Unreleased: replies go on while you are elsewhere

### Added

- A notification when the assistant's reply ends or fails, or needs you (an approval or a
  question), and the chat isn't on screen: a toast,
  and a desktop notification if notifications are on. Stopped replies say nothing.

### Changed

- The chat follows replies with `EventSource` from `GET /api/ai/conversations/{id}/events`, which
  replays what a returning or reconnecting page missed. Sending a message and deciding approvals
  now answer 202 with no body.

### Fixed

- Leaving the chat or reloading the page mid-reply lost the live reply; queued messages were lost
  on leaving. The open chat is now reopened, and errors of the latest reply are still shown.
- A message is saved before its reply is written, so it survives a server that dies.

## Unreleased: a message sent while a reply is being written is kept

### Fixed

- A message sent in a chat that was still loading, or that was already being answered elsewhere,
  was refused with "A reply is still being written" and lost. It now waits in the queue and is
  sent when the reply ends. A message that fails to send goes back in the box.

## Unreleased: play the exported build

### Added

- **Play build** on the Play page, and `start_game(kind="build")` for agents: runs the last export
  of a Godot (desktop) or Vite game, with pictures and input, and records whether it passed.

## Unreleased: a failed criterion fails the test run

### Fixed

- A test that printed `APOLLO-CHECK <key> fail` and still ended well counted as a successful run.
  It now fails, and counts toward the block on a branch that keeps failing its tests.

## Unreleased: more runs sandboxed

### Changed

- On macOS, Godot's window and export, the main folder's runs, and a web game's tests, simulation
  and build are now sandboxed too. A game that needs the network, a controller or the clipboard
  doesn't get it; `APOLLO_SANDBOX=0` turns the sandbox off. See `docs/SECURITY.md`.

## Unreleased: a Poly Haven download asks first

### Changed

- `get_polyhaven` shows an Approve card in the chat before it downloads. Tools outside Apollo's
  chat no longer get it.

## Unreleased: pictures on asset cards

### Fixed

- Cards on the Assets page showed an empty box for assets whose pipeline renders no thumbnail. They
  now show the model or image itself.

## Unreleased: staying signed in

### Changed

- You stay signed in until you sign out. Each visit renews the session; before, it ended 30 days
  after signing in. A browser left unused for 400 days has to sign in again.

## Unreleased: tests that hang

### Fixed

- A Godot test, simulation or editor script that a script error stops before `quit` no longer runs
  until its time limit. After a script error and 30 s with nothing more printed, the run is stopped
  and fails.

## Unreleased: Claude Code in the chat, installed from the app

### Added

- Models & tools installs `claude-agent-acp`, which lets Claude Code answer in the chat. It shows
  the size, source and Anthropic's terms first, and installs pinned packages without running their
  install scripts.
- Models & tools installs Node.js.

## Unreleased: acceptance criteria that run

### Added

- A test reports on an acceptance criterion by printing `APOLLO-CHECK <key> ok` or `fail`. The
  branch review shows each criterion as passed, failed or not checked, about the code shown there,
  and the merge dialog says how many have not passed. Agents see the same states.

## Unreleased: changing what is on the canvas

### Changed

- The agent can change part of an interface it showed instead of sending all of it again. Blocks
  that stay keep what you typed into them.

## Unreleased: a game team

### Added

- Specialists with a job of their own: producer, designers, writer, programmers, artist, audio
  and QA. A game adds or changes them in `apollo/team/`.
- With delegation on, the assistant hands work to them. A change one of them wants to make shows
  its own Approve card, with its name.
- Tasks have a role and can wait for other tasks. A task's chat works as its role.
- A branch whose tests fail three times in a row is blocked for agents until you let them try again.
- Agents from outside read the roles (`list_team`, `read_role`) and the `lead-team` skill.
- Tileset pipeline: a sheet or drawn tiles become an atlas and a Godot `TileSet`, with seam checks.
- Material pipeline: a repeating picture with normal, height and roughness estimated from it, and a
  Godot material. Both are loaded in Godot before packaging.
- `get_polyhaven` downloads a Poly Haven asset for a model's build scripts.

### Changed

- On macOS, agents' build scripts and a task branch's headless Godot runs are sandboxed: no
  network, nothing else of yours to read, writes only where listed in `docs/SECURITY.md`.
  `APOLLO_SANDBOX=0` turns it off. A build script that downloaded files itself no longer can.

## Unreleased: a failed script is not a pass, and approvals can wait

### Fixed

- Godot tests and simulations that hit a script error now fail, even when Godot ends well. A game
  that never loaded could print "0 failure(s)" and pass.
- Claude Code gave up on an Apollo tool after a minute, so an approval card answered later, or a
  long test run, reached the agent as a timeout. It now waits as long as the reply may.

## Unreleased: what a task must do, and which code was tested

### Added

- Tasks have acceptance criteria, shown with the task and beside its diff. While a task has a
  branch, Apollo's task tool won't change them; an agent with file access can still edit
  `apollo/tasks.json`.
- Tests, simulations and exports record the commit and the code they ran. The overview and the
  Build page say when the code has changed since.

## Unreleased: a canvas beside the chat

### Added

- On a wide screen, what the agent draws opens on a canvas beside the chat. Changes replace it,
  earlier versions can be stepped through, and one click asks to shorten it or add a chart.
  Question forms stay in the chat.

## Unreleased: pages the agent writes

### Added

- The agent can give the person a page of its own, such as a calculator or a diagram. It runs when
  Run is pressed, in a sandbox that cannot read Apollo, and its code can be read first. WebRTC can
  still reach the network from it (ADR 0012).

## Unreleased: the chat's interface appears as it is written

### Added

- Blocks the agent shows appear one by one while it writes them, each checked first. This works
  with models Apollo calls itself, not with external agents.

## Unreleased: what a full loop with an agent showed (game studio)

### Added

- **Unity** games run from Apollo: a player is built from Apollo's own copy of the project, with
  pictures, clicks, keys and pause. Without a build profile, export builds for this machine.
- `run_editor_script`: an agent changes scenes and levels with the engine's own API (Godot, Unreal,
  Unity) on a task's branch.
- `simulate_game`, `game_watch`, `edit_design`, and rewording or removing a task.
- `game_input` can pause and speed up a game; `start_game` can start as a new player or with a seed.
  Godot and Unity say what sounds played beside each picture.
- A per-project switch, off by default, that lets agents run a game without the Approve card.
- **Fab** as a model source: free glTF listings open to AI. You accept each listing's licence when you
  approve its download.

### Changed

- Runs from Apollo keep their own save files, so trying a game leaves your saves alone.

### Fixed

- Unreal test and script output, and Unity's failed test names, now reach the log.
- `game_overview` said there were no tests after a branch was merged.
- On Linux, a game could not open a window on a desktop that needs `XAUTHORITY`.
- Your own mouse over the game window no longer plays along once an agent sends the mouse.

## Unreleased: charts and choice chips in the chat

### Added

- The agent can draw line charts, and bars or lines with up to four series. Values are written on
  the marks.
- A form field can offer chips, to pick one or several.

### Changed

- A chart value that is not a number, such as "1.0 m", is sent back to the agent instead of being
  drawn as nothing.

## Unreleased: model pictures and layout in the chat

### Added

- Tiles of 3D files show a picture of the model, drawn in the browser, instead of an icon: in the
  chat's galleries and wherever files are listed as tiles.
- The agent can put two blocks side by side and group blocks into tabs.

### Changed

- Only a form is boxed in what the agent shows, and two or three files in a gallery are drawn
  larger.

## Unreleased: agents use the chat's interface

### Fixed

- oh-my-pi can use Apollo's tools directly. It reached them through its shell, so each call asked
  for approval and `show_ui` drew nothing.
- `show_ui` no longer shows an empty box when a block has nothing to draw: the agent is asked
  again.

### Changed

- Agents are told when to show something with `show_ui`.

## Unreleased: design the game, let agents play it, three.js (game studio)

### Added

- **Design**: the game design document, a Markdown page per subject in `apollo/design/`, written by
  hand or with an agent, and tasks planned from it. Tasks can say what to build and how to check it.
- Agent tools for the game itself: read everything about it, write design pages and tasks, run it,
  see it, click and type in it, read its log, export it. Two skills: design-game and build-game.
- **Unreal**: agents and Play take pictures of the running game and click and type in it, through a
  plugin Apollo builds outside the game.
- **Unreal**: installed engines are found by themselves; a new C++ game; Play compiles, runs, tests
  and packages it. The import check now has its script.
- **Unity** (never run against a real Unity): tests and build-profile builds.
- **three.js games**: Settings → Projects makes one; Play installs its packages (asked first),
  runs it in a browser, runs `npm test` and builds it.

### Fixed

- On Linux the page could miss a new run until it wrote again.

### Removed

- `python -m tools validate unreal`, which imported modules that are not in this repository.

## Unreleased: export a Godot game (game studio, phase 4)

### Added

- **Export** on the Play page builds the game, or a task's branch, with a preset from its
  `export_presets.cfg`, and shows where the file is. It goes to Apollo's data folder, not into the
  game.

## Unreleased: media in the chat

### Added

- The agent can show a video and a gallery in the chat. A gallery holds up to 48 files of asset
  versions: pictures, models, sounds and videos, each opening large, 12 to a page.
- Pictures a tool returns, such as `view_model`'s, are shown under its call.

## Unreleased: run the game and note what is wrong (game studio, phase 3)

### Added

- **Play** runs a Godot game or a task's branch, shows its log, takes a picture of it and runs
  `tests/run_tests.gd`. Running a branch asks first: it holds code an agent wrote.
- A note pinned on a picture becomes a task, or goes to the branch's task, and the agent gets it
  with the picture's path and the spot.

## Unreleased: build a task on a branch (game studio, phase 2)

### Added

- A task on the Overview has **Build**: it makes a Git branch of the game in a working copy of its
  own and opens a chat whose agent works there.
- **Review** shows the branch's diff. **Merge** puts exactly that on your branch as one commit;
  **Discard** deletes the branch. Apollo never pushes.
- Settings → Projects can make a new, minimal Godot game.

## Unreleased: a project knows its engine (game studio, phase 1)

### Added

- Opening a folder detects its engine (Godot, Unreal, Unity or three.js) and records it in
  `apollo/project.json`.
- The Overview page shows the engine, a game brief and a task list, kept in the project's `apollo/`
  folder.

### Changed

- The home page is called Overview, and the sidebar is grouped into Build, Assets, Activity and Tools.

## Unreleased: a straight front view before the model

### Fixed

- `prop-3d-from-brief` used the concept as the front view, even when it showed the subject at an
  angle, which broke the mesh. It now draws a straight front view from the concept, draws the back
  and right side from that front, and makes the mesh from those views.

## Unreleased: external agents get what Apollo's own chat has

### Added

- Settings → Agent: custom instructions, skills (add, edit, delete, switch off) and saved notes.
- External agents can use your MCP servers, `run_pipeline` and `publish_asset`. Apollo makes the
  call, so their tokens stay in Apollo and each call waits for your Approve.
- External agents see your own skills, and are told to use Apollo's tools and skills first.

## Unreleased: OpenCode no longer draws with paid media models

### Changed

- OpenCode, run from Apollo's chat or automations, no longer gets its `generate_image` and
  `generate_video` tools, which bill the OpenCode account. Concept art goes through `prop-3d-from-brief`, which you approve.

## Unreleased: the chat remembers your model

### Changed

- A new chat starts with the model you picked last in this browser, also after a reload. If its
  provider was removed, it starts with the default model. Existing chats keep their own model.

## Unreleased: external agents can ask you questions

### Added

- A question from an external agent shows as the chat's question card, and the answer goes back
  to the agent. Before, Apollo didn't say it could take questions, so agents couldn't ask.

## Unreleased: see what the agent is making

### Added

- A live preview beside any page (eye button in the header): the open Blender's 3D viewport, and
  the newest model, picture, sound or video in the library with a file tree.
- The assistant chat is rebuilt on shadcn's chat components: reasoning, steps, approvals, plan,
  queued messages, sources, helper steps, terminal, traceback and check results, checkpoints,
  copy/edit/retry, context use, thinking effort and attached pictures and text files.
- Tool calls of one kind are grouped into a task, the plan is split into to do and completed,
  reasoning shows how long it took, replies can be marked good or bad, and code is coloured.
- An external agent's plan and the output of its running commands are shown as they come.
- `show_ui`: an agent can show numbers, tables, bars, models, pictures, sounds, code, forms and
  buttons in the chat, from a fixed set of blocks. It also draws the chat's own components: a
  plan, a task, a to-do queue, a file tree, a terminal, test results, a stack trace, sources and
  suggestions.

### Changed

- Pictures linked from a reply are no longer loaded from other sites.

## Unreleased: the page is told what changed

### Changed

- Asset, run, review and batch views load again when the server says their files changed, over the
  page's existing event stream, instead of on a timer. They poll as before when the stream is down.
- With desktop notifications on, one tab keeps listening while hidden, so a finished run or a waiting
  decision is announced when it happens.

## Unreleased: New asset starts with the assistant

### Changed

- On New asset, a prop, environment or character is made by the assistant by default. Pipelines are
  under "How to make it". Other categories go straight to pipelines and no longer offer the assistant.

## Unreleased: approve the concept and its views before the model

### Changed

- `prop-3d-from-brief` waits for approval of the concept, draws the back and right side, and waits
  again before making the mesh from them; the mesh no longer has a gate of its own (the validation
  gate still shows it). `views=none` and hf-trellis use the concept alone. A model made from four
  views cannot take a skin.

## Unreleased: assistant side panel

### Added

- A button in the page header opens the assistant in a panel at the right of any page. It stays
  loaded between pages and is full screen on narrow windows.

## Unreleased: the Kiln features that were missing

### Added

- An assistant chat for each asset, and what past asset chats cost.
- Note pins stay with their bone or mesh as a model moves.
- A largest texture size for the web export; identical textures are written once.
- A USDZ check against AR Quick Look rules (usd-core, from Models & tools), without shader property
  types.

## Unreleased: Blender MCP, compression and validation

### Added

- Agents make and change models in the person's open Blender through Blender MCP, without an
  approval step (ADR 0010), with the Blender Foundation's MCP server. Models & tools downloads and
  installs it, Apollo gives it to its assistant and to the agents it runs, and `open_blender` starts
  Blender when it is not serving. Results come back with `import_project_model` as a new version, keeping
  the earlier version's licences and finishes and refusing a lost rig.
- Exports `meshopt` and `ktx2`, fit coupon shape and size, and a glTF validator check (Models &
  tools installs gltfpack's release build and the Khronos validator).
- More of blender-kiln's guidance in the skills, after a file-by-file comparison.

### Changed

- The agent tools `create_model` and `change_model` are removed.

## Unreleased: the rest of blender-kiln, second pass

### Added
- Import FBX, OBJ, STL, glTF and blend models, several files at once or by dropping them.
- Rigging, preset motions, quadruped gaits and a motion check with Apollo's own copy of blender-kiln's
  scripts; `animate-3d`; UniMate text-to-motion behind a non-commercial licence a person approves.
- Agents can inspect a model, see close-ups, clip frames and crops of the reference picture, set
  check options, keep a per-asset log, ask for a pipeline run, and see and drive the open page.
- Viewer controls, notes with close-ups and object names, history, fix buttons.
- Download bundle with per-part STL and .blend, variations, batches, finishes with roughness and
  metallic, project target and detail tiers.
- Skills rewritten from blender-kiln's in full, with a new animate-asset skill.

### Changed
- A model over its triangle budget is a warning, not a failed validation.
- Imported, downloaded and finished versions are checked and get a thumbnail.
- The blender-kiln plugin is no longer needed for rigging.

## Unreleased: live view, phone preview, marketplaces and Hugging Face

### Added
- The model appears on the asset's page while a change script runs (`common.live()`).
- "View on a phone": a QR code to the model in AR, served on the local network while the window is
  open, at most 15 minutes.
- Models from Sketchfab and Poly Pizza, downloaded after a person has seen the author and licence.
  Your keys are stored encrypted on the Models & tools page. Downloads are untried with a real key.
- Online generation on public Hugging Face Spaces: FLUX.1-schnell pictures and TRELLIS models,
  only on runs you opt in to. TRELLIS has not been seen to finish.

### Changed
- Only a person can opt a run in to remote services: an agent's MCP token is refused.
- Change scripts no longer see `*_API_KEY`, `*_TOKEN` and `*_SECRET` environment variables.

## Unreleased: game studio plan

- Decided: Apollo becomes a game studio for Godot, Unreal, three.js and Unity (ADR 0009). The plan
  is `docs/GAME_STUDIO.md`. Documentation only.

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
- Licence deny-list extended with the disqualified models:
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
  (`source=image`, 604.84s).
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
- C6: real Pixal3D image-to-3D run through `prop-3d` (`source=image`), `lantern-prop-076553 v0001` → `exported`.

### Known
- `@google/model-viewer` 4.4 needs three ^0.183 and is unused (`components/model-viewer.tsx` deleted, KNOWN_ISSUES #17).
- Remaining peer warnings: eslint 10 vs older eslint plugins (pre-existing).

## Milestone A (foundation and decisions), 2026-12-18

### Added
- Documentation set: product vision, repository audit, architecture, integration contract, plugin SDK, pipelines, asset
  quality, security, testing, development, roadmap, known issues, ADRs 0001–0006, agent handoff.
- Agent rules in `AGENTS.md`.
- First core modules in `backend/tools/core/` (hardware probe, licence records, provider contract,
  GLB reader, process runner, program locator, Blender scripts); wired and tested in session 3.

- Built-in providers for three local text-to-asset compilers (`backend/tools/core/providers/textart.py`):
  `kiln3d` (KILN, kiln3d.dev: text → GLB; real builds tested on macOS arm64), `pagan` (PAGAN, pagan.top:
  text → sprite sheet) and `segan` (SEGAN, segan.top: text → WAV/OGG). PAGAN and SEGAN are written from their
  docs and have not been run. New capabilities `mesh|image|audio.compile.from-text`. Tests in `test_textart.py`.
- Integrations page lists KILN, PAGAN and SEGAN with their installed version.
- Planned 2D and audio checks in `docs/ASSET_QUALITY.md` §4 (block size, palette, tile repeat, anchor,
  colour space; true peak and loudness), and roadmap D9: Steam AI-content disclosure export.

### Fixed (docs)
- Audio loudness targets: −24 LUFS ±2 by default (the game's audio direction), not −16/−14 LUFS.

### Changed
- Requirement: Windows, Linux and macOS on any hardware (ADR 0002).

## 0.1.0: initial import (c4753cf)
Local web tool for a game's asset pipelines and agents.
