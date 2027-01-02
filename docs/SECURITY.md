# Security and trust boundaries

Apollo runs programs on the user's machine on the user's behalf. Assume every downloaded model,
custom node, plugin, third-party script and agent-written file may be hostile.

## 1. Boundaries

| Boundary | Control | Status |
|---|---|---|
| Browser → server | accounts with Argon2 passwords, session cookie (ends at sign-out: each visit renews it for 400 days) + CSRF header on writes, login throttle; every `/api/studio` route needs an admin. Binds `127.0.0.1` by default; serve other machines behind a TLS proxy. Create the first account right after first start: until then whoever reaches the port can. The old Host/Origin allow-list (`proxy.ts`) is gone | built |
| Agent → commands | `run_command` asks an admin before each run, and leaves out what only a person decides or another tool checks harder (`commands.NOT_FOR_AGENTS`) |
| Server → commands | the browser sends a command *path* + form values; argv is built from the CLI schema (`hephaestus_server/commands.py`); ids that could read as options are refused; no shell strings | built |
| Server → files | `muse_studio/files.py` confines reads to the readable folders, following links first; files are served sandboxed | built |
| Core → providers | argv lists only (`tools.core.procs`), never `shell=True`; each run writes in its own stage folder | in progress |
| Blender | `--factory-startup` (no user add-ons or startup scripts), `-b` headless, only Apollo's scripts and, unapproved, agents' build scripts (ADR 0011), which run sandboxed on macOS (below) | in progress |
| Blender MCP | only while a switched-on skill needs it: code runs in the person's open Blender, **not sandboxed and not approved** (below, ADR 0014) | built |
| pixel-engine | offered while installed, without approval; its scripts read and write only `apollo/incoming/` or a workflow step's folder, by pixel-engine's own check (ADR 0015) | built |
| Plugins | never auto-discovered; only `module:Class` entries in `APOLLO_PLUGINS` are imported | in progress |
| Custom node packs | found in `apollo/nodes/` and listed without running their code. A person approves a pack's files by hash (web app; not an agent tool or MCP), a change asks again, and the run uses a copy checked against that hash. **Not sandboxed**: an approved node has the person's rights and can read any file, so the web app's file limits do not hold for it. An agent with a shell could write the approvals file, as it could any of the person's files | built |
| Remote providers | `remote=True` providers never run without per-run opt-in; UI shows what is uploaded and what it costs | designed |
| Agents | run as the server's user, in the game repository. The chat shows Approve/Deny only for what the agent asks permission for. Apollo's assistant tools that change things need approval; none can decide an approval gate | built |
| MCP, full-control token | everything its owner can do in the web app, with no approval step: review gates, deletes, users, paid remote services. Approving a licence warning is not a tool: a person does it in the web app. Off by default, per token; not sign-in, passwords or tokens. Ends when the token is deleted or its owner stops being an admin. Changes are audited as `mcp.call` | built |

### What an agent writes and Apollo runs

On macOS these run under `sandbox-exec` (`hephaestus/sandbox.py`): agents' Blender build scripts, and the same scripts as `mesh.build` steps of a workflow (which also wait for a person);
a Godot game's tests, simulation, editor script, window, export and played build; and a web game's tests,
simulation and build. Game runs are sandboxed in the main folder and on task branches alike.

| | Build script | Game run |
|---|---|---|
| Reads | the library, the project folder, Blender | the game folder or branch copy, the run's home, the engine (Node's folder for a web game) |
| Writes | the model's `scripts/` (not earlier scripts), `apollo/incoming/` | the game folder or branch copy (not its `.git`), the run's home (the saves), an export's output |
| Environment | `PATH`, locale; `HOME` and `TMPDIR` inside what it writes | what Apollo gives a run; `HOME` and `TMPDIR` inside the run's home |

A Godot window also reads Apollo's capture script and writes the pictures folder and the folder
Apollo passes requests in; not the folder with the log and results. A Godot export gets a new home
with only a link to the export templates, which it can read.

Neither has network, can start programs through the system, send Apple events, ask the Keychain or
make links. A Godot window may also use the system services for windows, drawing, input and sound;
the clipboard stays closed. Under `/Users`, `/Volumes` and the temporary folders a program reads
only what is listed. The rest of the disk (system folders, `/opt`, `/usr`, `/Applications`) stays
readable: this is not a container. `APOLLO_SANDBOX=0` turns it off.

What can fail inside it: a game that needs the network (online play, a web test that opens a port),
a game controller, the clipboard, files linked from outside the game's folder, a Godot editor
setting kept in the home folder, and a Blender or Godot started through a wrapper script in a home
folder.

Still open:

- Linux and Windows have no sandbox: both run with the person's rights.
- Unity and Unreal are not sandboxed.
- A web game's window (its browser, the played build too) and `npm install` are not sandboxed. Install needs the network
  and runs packages' own scripts.
- A Godot export for another platform than Web, Linux, Windows or macOS is not sandboxed: it needs
  SDKs or keys.
- A sandboxed window talks to the window server. What that allows with the person's screen
  recording or accessibility permissions has not been tested.
- External agents (Claude Code and the like) run as the person, with their own network and keys;
  only what they ask permission for is shown.
- A build script can read the whole project folder, and what it prints goes to the model.
- No limit on CPU, memory or disk beyond a time limit.

### Blender MCP (ADR 0014)

The Blender Lab server is downloaded only when a person asks (pinned commit; its Python packages
come from PyPI unpinned). Apollo's assistant and ACP agents get it only while a switched-on skill
names a `mcp__blender__` or `mcp__Blender__` tool in `allowed-tools`.

- Code sent through it runs at once, **unsandboxed and unapproved**, on every OS, with the person's
  rights and network, and Apollo keeps no copy. The macOS sandbox above does not apply.
- Any switched-on skill, an admin's own or a downloaded one, turns it on for every chat, the task
  and team chats Apollo runs included. Switching the skill off takes it away from the next reply.
- The add-on listens on 127.0.0.1:9876 without authentication: while Blender serves, any program
  on the computer can run code in it. Closing Blender ends that; switching skills off does not.

## 2. Credentials

- API keys come from environment variables or the OS keychain (macOS Keychain, Windows Credential
  Manager, libsecret), never from manifests, logs, `version.json` or job records.
- `.env*` files are gitignored. Logs are written by tools; providers must not echo secrets.
- Manifests record *that* a remote service was used (provider, endpoint, time, what was sent),
  never the credential.

## 3. Untrusted inputs

- **Imported files** are copied into the stage folder and parsed by bounded readers (the GLB reader
  checks every accessor against buffer bounds). Files go to Blender/Godot only inside the user's
  own machine, the same trust level as opening them by hand.
- **Archives** (future: asset packs): extract with member-path checks (no absolute paths, no `..`,
  no symlinks escaping the target), size and file-count limits.
- **Model weights**: prefer `safetensors`/GGUF; refuse pickle (`.ckpt`, `.pt`, `.bin` pickles) unless
  the user approves that specific file. Record the sha256 of weights a provider used when known.

Interface an agent asks for (`show_ui`) is data for a fixed set of components, with files only by
asset, version and path inside the version. The exception is a `custom` block (ADR 0012): HTML and
script that run in a sandbox when the person presses Run. It cannot read the app, but WebRTC can
still send its contents out. A button or form sends a chat message as
the person when they press it. Replies do not load pictures from other sites. A text
file attached to a message goes to the model and is not counted as the person's own words when a
call is judged for approval. An
external agent's question is shown as text and buttons only; what is answered goes to that agent and
is kept in the chat, so don't type a password or key into one.

### Roles from a game's folder

`apollo/team/*.md` comes with the game, so someone else may have written it. It becomes an agent's
instructions. It can only choose among Apollo's tool groups and cannot skip an Approve card; links
are not followed. On a project switched to unattended, read its roles first.

## 4. Downloads and installs

- No provider downloads anything from `detect()` or `run()`.
- Installs are shown as instructions, with size, licence and source; the user runs them or
  approves them explicitly. Upstream install scripts (`install.sh`, `install.ps1`) are read
  before they are recommended.

### Marketplaces and Hugging Face Spaces

- Only https, only the services' own hosts, redirects checked; a key is never sent on to another
  host. Sizes are capped; an archive cannot write outside its folder, and a glTF cannot name files
  outside it.
- A download waits for a person (stage `download`), like a change script.
- A licence is what the uploader declared: never recorded as commercial-clear.
- Keys are sealed with the data folder's secret key, never returned, and only a signed-in person
  can set them. An approved change script runs with your rights and could read them from disk.
- Prompts and pictures leave the machine only on a run a person opted in to.

### Phone preview

A second server, not Apollo's own, started by a person: it listens on every network interface,
serves one version's page and AR files read-only under a random token, over plain http, and closes
when the window does or after 15 minutes. Anyone on the network who has the address can fetch the
model meanwhile.

## 5. ComfyUI (`comfy.run`)

ComfyUI is the person's own installation. A workflow runs there with its custom nodes, which Apollo
neither installs, sandboxes nor pins (ComfyUI-Manager was abused in 2026 to install malicious custom
nodes, CVE-2025-67303). Apollo:

- talks to it on this computer only, through no proxy;
- runs a workflow only after a person approved that exact file, seeing its node classes and models;
  agents cannot approve one;
- refuses pickled model files (safetensors and GGUF only) and nodes ComfyUI marks as paid API nodes;
- records its models' licences as `unknown`.

The limit of this: a custom node named in an approved workflow does whatever its code does, and can
change in ComfyUI after the approval. Start ComfyUI with `--offline` and without ComfyUI-Manager;
Apollo does not check that you did.

The loading nodes (`diffusion.*`) read `.safetensors` checkpoints only, with the Hugging Face
libraries set offline. A pickled `.ckpt` is never listed.

## 6. Licence safety (legal, not security, but enforced the same way)

- `hephaestus/lib/licences.py` deny-list (MusicGen, AudioGen, AudioLDM2, FLUX.1-dev, FLUX.2 klein 9B,
  Qwen-Image-2.1, Hunyuan*, SDXL Turbo…) gives the warning text for a model name.
- **rembg's default model is BRIA RMBG (non-commercial)**: any background-removal provider must pass
  an explicit model (BiRefNet) and the deny-list gains `rmbg`/`bria`.
- Providers whose licence records are `non-commercial` or `territory-restricted` are `unsupported`
  until a person approves the warning in the web app (owner, 2026-12-26). The accept route is not an
  MCP tool and the command runner refuses `component accept`. An agent with a shell on this machine
  can still run the CLI: the approval guards Apollo's interfaces, not the machine.
- **Add-ons** run other people's code with your account and are not sandboxed. Installing needs a
  person to read the plan (same two guards as above), the commit is pinned, git allows only https,
  ssh and file, and setup runs with Hugging Face downloads off. Once installed, an agent may run its
  tools through a pipeline.

## 7. Resource exhaustion

- Heavy jobs queue one at a time per machine (existing heavy lane).
- Providers declare memory minimums; the registry refuses `other-machine` providers before running.
- Stage timeouts exist for checks; generation stages may run without a limit (a 9-minute Pixal3D
  run is normal on an M1) but are always cancellable, and cancel kills the process tree.
- Disk: free space is shown in the hardware panel; providers declare `disk_gb` where known.

## 8. Reporting

Security issues: open a private report to the repository owner; do not file public issues with
exploit details.
