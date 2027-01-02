# Plan: catalogs for skills, plugins, MCP servers and everything else that is added

Status: **[in progress]**, 2027-01-01.

Built: on `feat/catalog`, the catalog core with skills, MCP and plugin kinds, update
review, page and `catalog` command, export of skills, `run_skill_script` (no sandbox), the bundled
library skills moved out, skill sets for roles and `agent.run`, two skill workflows. On
`feat/unirig`, §5.1 (never run: no NVIDIA machine). On `feat/blender-mcp`, §4.3 (no live session).

Built since: one preferred skill per job (§6.2), for all or per project, and comparing them for contradictions.

Not built: choices per role or node (a role or node can name its skill); actions with typed inputs and many outputs (§7); the other
catalogs (add-ons, node packs, workflows, roles, game templates) and moving plugins onto the core;
MCP Registry search; per-reply flags (§3.5); export of MCP servers; Material Maker; GeoMeshy as a
program; the VFX ports; a fork job (no fork is needed yet). Facts about other projects come from
their pages and docs on that date; none of them was installed or run.

## 1. Goal

Third-party skills, plugins, MCP servers and tools are not copied into this repository. One catalog
mechanism serves a separate catalog for each kind of thing. A person adds from a catalog, or by hand,
and Apollo installs, updates, rolls back and removes; agent things are offered to whichever agent
answers.

## 2. What exists today

| Piece | Where | Gap |
| --- | --- | --- |
| Plugin install: Git at a tag or commit, approval by file hash | template, `prometheus/plugins.py` | Apollo's own `plugin.json` format only; no update check |
| Skills: bundled, plus `<data>/assistant/skills` | `prometheus/assistant/knowledge.py` | nothing installs or updates them |
| Skills reach every external agent through Apollo's MCP endpoint (`list_skills`, `read_skill`) | `studio/tools/skills.py` | text only: the agent gets no folder to run scripts from |
| MCP servers an admin adds, offered to agents through the same endpoint | `prometheus/assistant/integrations.py` | added by hand; no versions |
| Add-ons: Git at a commit, approval, optional list file (`APOLLO_ADDONS_INDEX`) | `hephaestus/addons.py` | its own installer; no update check |
| Node packs and ComfyUI workflows: approval | Workflows page | no install from an address, no updates |
| Downloads tab for programs and models | `components.py` | entries are written in code |

There are already several installers with their own pinning and approval. The catalog core replaces
what they repeat; it is not one more beside them.

## 3. Design

### 3.0 One core, a catalog per kind

The core does what every kind needs: sources, add by hand, pinning, hash, licence, approval, update
check, roll back, remove. Each kind registers its own catalog: the fields of an entry, how it is
checked and installed, and the page it shows on. A plugin can add a kind.

| Catalog | An entry installs | Add by hand | Where the code is |
| --- | --- | --- | --- |
| Plugins | a plugin | Git address or folder | template |
| Skills | one or many `SKILL.md` folders | Git address or folder | template |
| MCP servers | a command or URL | either, or a registry name | template |
| Add-ons | an `addon.json` repository | Git address | engine |
| Node packs | node folders | Git address or folder | engine |
| Workflows | workflow files, ComfyUI's included | file or Git address | engine, muse |
| Team roles | a role's instructions | file or Git address | `muse_studio` |
| Game templates | a new game's starting files | Git address or folder | Apollo |
| Models and programs | the Downloads tab's rows | programs only; a new model needs provider code, so it comes as a plugin | muse |

### 3.1 Items

A record holds: source (Git address and commit, local folder, MCP command or URL, or MCP registry
name), hash, licence (`unknown` if none), what it needs (programs, keys, paid services, OS), the
parts switched on (a person can leave skills out), and the approval.

Files live in `<data>/catalog/<kind>/<name>/` (installed ones keep their folder until moved),
outside the repository. The previous version is kept.

### 3.2 Sources

For each catalog:

1. A list shipped with Apollo: names, addresses and pinned commits only, no third-party files.
2. **Add by hand**: Git address and ref, local folder, or MCP command or URL.
3. Later, for MCP servers: search of the official MCP Registry (`registry.modelcontextprotocol.io`, still a preview).

### 3.3 Updates

Items update automatically (owner, 2027-01-01). Apollo checks daily and when asked, installs the
newer tag or commit, records its hash as approved, and shows what changed. The previous version is
kept: a person can go back, or pin an item so it stays.

This means new code from an item's authors, plugins and MCP servers included, runs with the
person's rights before anyone has read it. A taken-over repository would reach the machine.

An update still waits for a person where `AGENTS.md` already requires one: the licence changed, it
adds or changes a setup command (rule 5), or it brings a model or large download. The first install
is still approved.

### 3.4 Conversion

Keep the original files. Read them into the two open formats, [Agent Skills](https://agentskills.io)
and [Agent Plugins](https://agent-plugins.org/specification), and generate what an agent needs.

| Part | Converts to other agents? |
| --- | --- |
| Skills | Yes, same folder format. Text that names another agent's tools stays as written |
| MCP servers | Yes, only the config file differs |
| Commands | Mostly, as skills |
| Subagents | Partly: model names and tool lists do not map |
| Hooks | Only five shared events; the rest do not |
| Plugin code (OpenCode, Kilo, pi, omp modules) | No |

Apollo says for each agent what it left out, and never widens a permission.

**Clash to fix first:** Agent Plugins also uses a root `plugin.json`, with other fields. Apollo's
installer needs `title` and would refuse one. Tell them apart by `$schema`.

### 3.5 How an agent gets an item

1. **Apollo's MCP endpoint** (works today for agents that take HTTP MCP): skills and MCP tools.
   No conversion.
2. **Per reply, by flag**, for scripts, hooks and subagents: Claude Code has `--plugin-dir` and
   `--mcp-config`; omp and Copilot have `--plugin-dir`; pi has `--skill`. Whether the ACP adapters
   Apollo starts pass these on is **not verified**.
3. **Export to your own agents:** writes into their user folders, for use outside Apollo.
   Only on request, and removable.

Never write converted files into the agent's working folder: that is the game's repository
(`features/studio.py`), and `AGENTS.md` rules 5 and 8 apply. (Today `add_opencode_plugin` already
writes `.opencode/plugins/` there; look at that separately.)

Apollo's built-in assistant only reads skills today; §7.1 lets it run their scripts.

Write the skill and MCP adapters ourselves; they are small. [rulesync](https://github.com/dyoshikawa/rulesync)
and [vercel-labs/skills](https://github.com/vercel-labs/skills) (both MIT) are references, and would
add Node tools to install.

## 4. Moving the bundled skills out

| Folder | Today | Becomes |
| --- | --- | --- |
| `skills/gamedev` (80) | unchanged copy of awesome-gamedev-agent-skills at `07bce98` | catalog entry on the original, without `router`, `game-loop`, `game-docs`, as now |
| `skills/blender-kiln` (6) | rewritten for Apollo's tools | `lead-team` moves to `skills/apollo`; the other five are removed, and the catalog entry is the original blender-kiln (§4.2) |
| `skills/apollo` (2) | Apollo's own | stays |

Also to change: `OWN_SKILLS` and `ENGINE_SKILLS` in `studio/tools/skills.py` (take them from item
metadata), `test_studio.py`, `roles/artist.md` if it names moved skills, and the notices. A fresh
install has no library skills until the person approves the first download.

An admin's own skills (`<data>/assistant/skills`) stay where they are and keep working. Bundled skills
are removed only in the step that makes their replacements installable; they stay in Git history.

The repository's own developer skills (`.agents/skills`, `skills-lock.json`) are not part of this.

### 4.1 Forks

An item that works as it is gets no fork. One that needs a change to work on any agent is forked, with its licence and
notices kept, and the catalog points at the fork.

- A `upstream` branch mirrors the original. The fork's `main` holds our changes, kept as small and
  separate as possible (added files rather than edited ones).
- A scheduled job in the fork fetches the original and merges it. A clean merge that passes the
  fork's checks is merged, and Apollo's autoupdate picks it up. A conflict opens an issue, and a
  person or an agent ports it.
- A heavy rewrite cannot be merged by Git. The fork records which original commit and files each
  rewritten file came from (`docs/KILN_PARITY.md` already lists them), and the job opens an issue
  with the original's diff.
- A fix that is not about Apollo can be offered to the original as a pull request, when asked.

### 4.2 blender-kiln: the original

The catalog installs [blender-kiln](https://github.com/elithril/blender-kiln) itself. From reading
the installed 3.0.0 (not run in another agent, newest version not checked), it needs no fork:

- The method is a plain `SKILL.md` with references and Python tools.
- The adapters handle the differences: the skill's folder must be named `kiln`, and Kiln Studio's
  `.mcp.json` uses `${CLAUDE_PLUGIN_ROOT}`.
- Other agents ignore its `allowed-tools` list.
- One part is Claude only: Kiln Studio's page starts `claude -p` for a request. With another agent
  the person asks it in its chat to act on the notes.

Step 2 tries it in one other agent. It is forked only if that fails.

What Apollo's rewrite added stays on Apollo's side, as a short skill in `skills/apollo`: save the
result with `import_project_model`, so that a change is a new version (`AGENTS.md` rule 6; Kiln
itself overwrites its working files), and how to do the job with `run_build_script`. `lead-team`
moves there too. Apollo's built-in assistant gets Blender MCP and the skill-script tool (§7.1), so it
can follow the original as well.

### 4.3 Blender MCP, for skills that need it

A skill entry can require an MCP server. Apollo gives an agent Blender MCP only while such a skill
is switched on, its own assistant included (as ADR 0010 did). `run_build_script` stays the way for
everything else.

| Server | Notes |
| --- | --- |
| Blender Lab (official), default | what Apollo used before (ADR 0010: v1.0.3, pinned); GPL-3.0-or-later, downloaded, not shipped. Its current version is **not checked** (blender.org refused the request) |
| [MCP for Blender](https://github.com/ahujasid/mcp-for-blender), optional | GPL-3.0; telemetry on by default (set `DISABLE_TELEMETRY=true`); its local socket has no authentication |

Commit `1932582` removed the download, the component and `open_blender`, so most of it can be taken
back from Git.

Both need a running Blender with the add-on, so not a server without a screen. Code sent this way
runs at once, outside the sandbox `run_build_script` has on macOS, and is not kept. Results still
come back as new versions (`import_project_model`).

Needs a new ADR (0014) that changes 0011, and changes to `AGENTS.md` rule 7 and `SECURITY.md`.

## 5. The projects that were asked about

### Catalog entries

| Project | What | Licence | Watch out |
| --- | --- | --- | --- |
| [awesome-gamedev-agent-skills](https://github.com/gamedev-skills/awesome-gamedev-agent-skills) | 82 game skills | Apache-2.0 | already bundled |
| [gamedev-craft](https://github.com/ndragun92/gamedev-craft) | 20 audit and playtest skills | MIT | screenshots have other terms |
| [agent-sprite-forge](https://github.com/0x0funky/agent-sprite-forge) | 2D sprites, maps, video to sprite | MIT | Python packages, ffmpeg; images come from the agent's provider |
| [effekseer-vfx-skill](https://github.com/kanaworksai-hue/effekseer-vfx-skill) | game VFX with Effekseer | MIT | Godot 4, about 250 MB setup; previews need a window |
| [nb3-pixel-craft](https://github.com/cayden970207/nb3-pixel-craft) | pixel-art kit | MIT code, CC0 pictures | paid image model (about $0.025 a picture) |
| [GeoMeshy](https://github.com/LucasLuchetta/GeoMeshy) | models as code: MCP server and skill | MIT | built with Rust; no sandbox; macOS not confirmed; four weeks old |
| [Anyone3D](https://github.com/CharlieDreemur/Anyone3D) | portrait to editable Blender head | MIT | needs an image model; optional paid services that upload the portrait |
| [via](https://github.com/softmarshmallow/via) | world compiler for Godot: CLI and skill | MIT, CC0 assets | alpha |
| [ThreeNative](https://github.com/ThreeNativeHQ/threenative-engine) | three.js engine with asset MCP servers | MIT | add only the MCP servers; each download source has its own terms |

### Tools inside Apollo

| Project | How | Before building |
| --- | --- | --- |
| [Material Maker](https://www.materialmaker.org/) (MIT) | program on the Downloads tab, and a node that exports a material | try its command-line export; check the bundled materials' licence |
| [UniRig](https://github.com/VAST-AI-Research/UniRig) (MIT code and weights) | rigging provider for NVIDIA cards (§5.1) | training data licence not checked |

### 5.1 UniRig on NVIDIA

A second rigging provider (`provider.rig=unirig`) beside SkinTokens, which Apollo already has and
which is UniRig's successor. UniRig asks for 8 GB of GPU memory; SkinTokens' authors ask for 14 GB.

- A folder in `muse/models/unirig/` with its own Python 3.11 environment and a Downloads tab row.
- Declares CUDA only, 8 GB. Linux first; Windows is not stated upstream (its launch scripts are
  bash), so call the Python entry points and declare it only once tried.
- Checkpoints from `VAST-AI/UniRig`: skeleton (1.44 GB) and skin (4.38 GB,
  `skin/articulation-xl/model.ckpt`). Both are downloadable, though the README still lists skinning
  as planned. Downloaded when the person asks.
- Three steps: skeleton, skin, merge onto the original mesh. Bone names then go through the same
  renaming as SkinTokens, so motions and engine exports work.
- Needs `spconv`, `torch_scatter`, `torch_cluster` and `flash_attn` built for the machine's CUDA.
- Not proven until it has run on an NVIDIA machine.

### Source to port later (a VFX and procedural area)

[vfx-forge](https://github.com/kevintngo/vfx-forge) (WebGL effects),
[procedural-fire](https://github.com/Leonxlnx/procedural-fire) (WebGPU fire; says MIT and ISC),
[OpenFX](https://github.com/selimagirel/OpenFX) (pixel effects; some asset licences unclear),
[astra-hand](https://github.com/petergpt/astra-hand) (procedural hand, CPU),
[GameDev-AI](https://github.com/csdjk/GameDev-AI) (shader gallery; some assets have their own terms).
All are MIT in their own code.

### Not for Apollo

- [World2Code](https://github.com/Westlake-AGI-Lab/World2Code): no licence, code not released.
- [nobody](https://github.com/EddizEge/nobody): a rendered head demo. Read it for skin and hair shaders.
- [shorts-studio-skills](https://github.com/fahniazz/shorts-studio-skills): video; belongs to Dionysus.

## 6. Many skills: fewer in view, and conflicts

Today a skill with the same name as another is silently ignored (`skill_folders`), and any agent can
read every skill that is switched on.

### 6.1 Only what the task needs

- A **skill set** is a short list attached to a project, a team role or a workflow node. An agent is
  shown those, with their descriptions.
- The rest stay findable by search (`list_skills(about=...)`, which exists), not listed.
- Engine filtering (which exists) moves from name prefixes to item metadata.

### 6.2 Conflicts

| Conflict | Found by | Solved by |
| --- | --- | --- |
| Same name | at install | names carry their source (`kiln`, `gamedev/godot-export`) |
| Two skills for one job | each skill is tagged with its job; an agent proposes the tags | one preferred skill per job, chosen by the person |
| Instructions that contradict (save over the file, or make a version) | an agent compares the skills of one job and reports | a fixed order: Apollo's rules, then the project's, then the preferred skill |
| Two MCP servers or hooks for one thing | at install | only one is switched on |

The preferred choice can be set for all, a project, a role or a node; the narrowest wins. Checks run
again after an update. A new conflict is reported and the earlier choice stays.

Apollo cannot control skills an external agent has installed by itself (your Claude Code plugins,
say). It can name the duplicates it sees.

## 7. Skills as nodes, workflows and tools

The `agent.run` node already runs an agent in the background as a workflow step, with a role, an
agent, a model, typed answers, file outputs, and approvals shown in a chat. This builds on it.

1. **Skills on `agent.run`:** a setting that names the skills the step uses.
2. **Actions:** a small file on Apollo's side, never inside the third-party skill, so updates need no
   fork. It names the skill, typed inputs and outputs, the instruction, the agent and what it needs.
   From one action Apollo makes a node in the editor, a tool the chat can call, and a page with a
   form. An agent can draft actions from a `SKILL.md`; a person approves them.
3. **Workflows:** actions chained and saved as templates, shipped by a catalog like any workflow.

Example: `sprite-sheet` uses sprite forge; takes a picture and a list of movements; gives a sheet
and its frame data.

Where a skill ships a script that does the whole job, the action runs the script, with no agent: it
is faster, costs nothing and gives the same result twice (`AGENTS.md` rule 7).

Limits of an agent step:

- It costs the agent's tokens, can give a different result each time, and can wait for approval.
- Apollo checks the outputs' types; a result is a new version marked `generated`.
- After an update, an action whose skill changed is marked untested until it has run again.

Built (2027-01-02): an action is a project workflow `action-<name>`, which the assistant writes with
`create_action` after a person approves, and Quick tasks shows it as a form. Inputs are text and
files; outputs are the first file of each kind. Not built: its own palette node, several files of
one kind, script-only actions, and marking an action untested after its skill changed. A run whose
agent wrote no file of the kind asked for still completes, with no result (that needs muse).

### 7.1 Limits this removes

| Limit | Fix |
| --- | --- |
| The built-in assistant cannot run a skill's scripts | A tool that runs the scripts an installed, approved skill names: argument lists, no shell (`tools.core.procs`), sandboxed on macOS only, as build scripts are |
| `agent.run` keeps one file of each type | An action declares a list of output files, and the node has them as outputs |
| Kiln Studio's send button starts only Claude | Use Apollo's notes, which already open an agent chat. No fork |
| A result differs from run to run | When an agent gets a job right, its script is saved as a fixed step, as build scripts already are. Creative steps still vary |
| An update runs code nobody read | An agent reviews each update's changes before it turns on. It waits for a person only if the review finds something. A review can miss things |

The review needs a model. Without one set up, the update installs and says it was not reviewed.

## 8. Steps

Each ends usable. The core and the first three catalogs are template work, then `update-app`.

0. **Check the unknowns:** per-session skill and plugin folders through each ACP adapter; the
   current Blender Lab MCP; Material Maker's export and GeoMeshy's build on macOS.
1. **Catalog core,** with the skills and MCP catalogs: add by hand, approve, autoupdate with
   agent review, pin, roll back, remove; a page and `apollo` commands.
2. **Move the skills out** (§4): the original blender-kiln, Apollo's short asset skill, and Blender MCP.
   The fork job is built when the first fork is needed.
3. **Plugins:** move the plugin installer onto the core; read Agent Plugins and Claude Code layouts;
   report per agent what is left out.
4. **Delivery:** per-reply flags, and export to your own agents.
5. **MCP Registry search.**
6. **Skills in use:** skill sets, jobs and conflicts (§6); then skills on `agent.run`, actions, the skill-script
   tool and many output files (§7).
7. **The other catalogs:** add-ons (move onto the core), node packs and workflows, then team roles
   and game templates. The Downloads tab keeps its recipes and gains update checks.
8. **Asset tools:** Material Maker, then GeoMeshy; VFX after that.
9. **UniRig** (§5.1): independent of the catalog, so it can be built at any point on an NVIDIA machine.

## 9. Decided (owner, 2027-01-01)

1. An item is forked only if it needs a change to work on any agent; forks are kept up to date.
   blender-kiln is used as the original.
2. Items update automatically.
3. Export to agents outside Apollo is included.
4. Blender MCP comes back, for the skills that need it.
5. The limits in §7.1 are fixed.
6. UniRig is supported on NVIDIA cards.
