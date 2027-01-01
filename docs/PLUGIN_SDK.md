# Plugin SDK: adding a provider

Read `docs/INTEGRATION_CONTRACT.md` first. Status: **[in progress]**.

## 0. Nodes, models and workflows from an installed plugin

An installed plugin (`docs/PLUGINS.md`: a Git repository, approved by a person) can also add to
the engine. Its `plugin.json` names folders of its own:

```json
"engine": { "nodes": "nodes", "models": "models", "workflows": "workflows" }
```

- **`nodes`**: a folder of node packs, as in `~/apollo/nodes/` (`docs/PIPELINES.md`). They need no
  approval of their own: approving the plugin approved these files. A pack of yours with the same
  name comes first.
- **`models`**: a Python package. Its `__init__.py` names `PROVIDERS` (§2), and for the Downloads
  tab `ROWS` and `RECIPES`, as a model's `component.py` does. Import your own modules relatively.
  The rules of §3 hold; licences that need approval still ask.
- **`workflows`**: `*.json` files, each a workflow (`nodes`, `inputs`) with `label`, `category`
  and `description`. They show among the templates as `<plugin>-<file>`.

Only a plugin whose files are exactly those approved, with the plugins it needs, is used. A model
runs in the engine's process with your permissions; a node pack runs in its own, as always.
The engine looks in `APOLLO_PLUGIN_DIR`, which Apollo sets to `<data>/plugins`.
[`examples/engine-plugin`](examples/engine-plugin) is a whole one, with a page, a dashboard card
and a replaced page too; build its web code first (`pnpm build-plugin docs/examples/engine-plugin`).

Finished runs are events for a plugin's server part: `@plugin.on("run.*")` hears
`run.completed`, `run.failed`, `run.cancelled` and `run.lost`, whose target is the run's title: the
command it ran.

The Python packages the plugin asked for (`python.requirements`, `docs/PLUGINS.md`) can be imported
by its models, and by a node pack: the app installs them, and the engine puts their folder on the
path after its own.

[`## In the workflow editor`](#in-the-workflow-editor) below says what web code can add there.

## In the workflow editor

A plugin's web code (`docs/PLUGINS.md`, Web code) adds to the editor with
`plugin.extend(point, item)`:

| Point | Item | Shows as |
| --- | --- | --- |
| `editor.node.menu` | `{ title, run(node), icon?, types? }` | an entry in a node's menu, on `types` or on all |
| `editor.toolbar` | `{ title, run(graph), icon? }` | a button on the canvas toolbar; `graph` is a copy |
| `editor.node.body` | `{ type, component }` | a part of every card of that node type; gets `node` |
| `editor.node.widget` | `{ type, param, component }` | the field of that setting; gets `id`, `value`, `onChange` |
| `editor.events` | `{ on(event) }` | told what changes |

`node` is `{ id, type, params, setParam(name, value) }`. Changing it through `setParam` is an edit
like any other: it can be undone, and the graph is checked. An event is `{ type: "added" | "removed",
node }`, `{ type: "connected", source, sourcePort, target, targetPort }` or `{ type: "run", node,
status }`; an undo says them too. What a function or component throws is shown and stays with the
plugin. An item that lacks something is left out, with a message in the browser's console. A
`title` is translated like a page's (`docs/PLUGINS.md`, Translations).

Not yet: sidebar tabs (the editor has no sidebar), entries in the canvas's own right-click menu
(it opens the node wheel; use a toolbar button), and hearing about node types being defined.

## 1. Built-in or plugin?

- **Built-in** (a model or anything installed: its own folder in `packages/muse/src/muse/models/`, with
  `provider.py`, `install.py` and `component.py`; a plain tool: a module in `muse/providers/`): general-purpose tools most users will
  want (Blender, Godot, ComfyUI, pixal3d.cpp). Reviewed with the rest of the code. A module there
  lists its classes in `PROVIDERS` and is found by itself; when several providers can do a stage, the
  lowest `order` gets it.
- **Plugin**: anything else, including private studio tools. Install it in Settings → Plugins
  (§0), or, for a module already on this machine, list it in `APOLLO_PLUGINS`. Either way it
  runs with your permissions.

## 2. Minimal provider

```python
# my_studio_tools/upscaler.py
from pathlib import Path
from tools.core import procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

class MyUpscaler(Provider):
    id = "my-upscaler"
    name = "My upscaler"
    kind = "local-process"
    homepage = "https://example.com/my-upscaler"
    capabilities = [Capability("image.upscale", "4x upscale", inputs={"image": "image.png"}, outputs={"image": "image.png"})]
    requirements = Requirements(accelerators=("cuda", "metal", "cpu"), min_memory_gb=4,
                                evidence="measured on M1 Pro 16 GB, 2026-12-18: 3.1 GB peak")
    licences = [LicenceRecord("my-upscaler weights", "commercial-clear", weights_licence="Apache-2.0",
                              source_url="https://example.com/my-upscaler/LICENSE", verified_on="2026-12-18")]

    def detect(self):
        exe = Path("~/my-upscaler/bin/upscale").expanduser()
        return ProviderStatus(exe.exists(), version="1.2", location=str(exe),
                              missing=[] if exe.exists() else [f"{exe} not found"])

    def run(self, ctx: StageContext):
        out = ctx.work_dir / "upscaled.png"
        procs.run([self.detect().location, ctx.inputs["image"], out], ctx.log,
                  timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        return StageOutput({"image": out}, kinds={"image": "image.png"}, model="my-upscaler-x4")
```

Enable it:

```bash
# macOS / Linux
export APOLLO_PLUGINS="my_studio_tools.upscaler:MyUpscaler"
# Windows (PowerShell)
$env:APOLLO_PLUGINS = "my_studio_tools.upscaler:MyUpscaler"
```

The module must be importable by the backend's Python (installed, or on `PYTHONPATH`).

## 3. Rules a provider must follow

1. Write only inside `ctx.work_dir`; never modify inputs.
2. Use `tools.core.procs.run` for subprocesses (cancel, timeout, tree-kill, log). Never `shell=True`.
3. `detect()` is quick and side-effect free. No downloads, ever, from `detect()` or `run()`.
4. Licence records: one per component. `commercial-clear` requires `source_url` and `verified_on`;
   if you have not read the licence, use `unknown`.
5. Requirements cite evidence. Say "unverified" rather than guess.
6. Remote providers set `remote = True`, `network = True`, `uploads_user_data` truthfully, and `cost`.
   Credentials come from environment variables or the OS keychain, never from manifests or logs.
7. Cross-platform: `pathlib`, argv lists, no POSIX-only calls without a Windows branch. Declare the
   OSes you actually support in `Requirements.os`.
8. Deterministic when possible: accept and return `seed`.

## 4. Testing a provider

- Contract test: `python -m unittest tools.tests.test_provider_contract` checks every registered
  provider (ids, kinds, licence fields, `detect()` returns quickly). *(designed)*
- A mock run is fine in CI; a real run is required before the provider is called "verified",
  recorded with machine, version, time and output recorded.
