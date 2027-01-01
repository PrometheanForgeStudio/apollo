"""Custom nodes: a connected set of them runs as one stage, in a worker process of its own."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from hephaestus import app_plugins, nodes as nodepacks, procs
from hephaestus.licensing import LicenceRecord
from hephaestus.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

WORKER = Path(__file__).resolve().parent.parent / "nodes" / "worker.py"


def copy_approved(name: str, wanted: str, into: Path) -> Path:
    """The pack's files as approved, copied, so that what runs is what was checked."""
    pack = nodepacks.PACKS.get(name)
    if pack is None:
        raise RuntimeError(f"node pack {name} is not installed")
    files = nodepacks.files_of(pack.path)
    pack.hash = nodepacks.digest(files)
    if pack.hash != wanted or not nodepacks.approved(pack):
        raise RuntimeError(f"node pack {name} changed or is not approved; approve it on the Workflows page")
    folder = into / name
    for relative, content in files:
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return folder


class NodeWorker(Provider):
    order = 760
    id = "node-worker"
    name = "Apollo node worker"
    kind = "python-worker"
    homepage = "https://github.com/promethean-works/apollo"
    capabilities = [Capability("nodes.run", "Run custom nodes")]
    requirements = Requirements(accelerators=("cpu",), evidence="runs on the pipeline's own Python")
    licences = [LicenceRecord("Apollo node worker", "not-applicable")]

    def detect(self) -> ProviderStatus:
        return ProviderStatus(True, None, str(WORKER))

    def python(self) -> str:
        return sys.executable

    def environment(self) -> dict | None:
        return None

    def builtin_code(self) -> dict[str, str]:
        """Folders of nodes that ship with the app, by pack name, for a provider that has some."""
        return {}

    def run(self, ctx: StageContext) -> StageOutput:
        graph, packs = ctx.params["graph"], ctx.params["packs"]
        out = ctx.work_dir.resolve()
        with tempfile.TemporaryDirectory() as tmp:
            code = {name: str(copy_approved(name, p["hash"], Path(tmp))) for name, p in packs.items()}
            if any(node.get("builtin") for node in graph):  # the app's own code: nothing to approve
                code.update(self.builtin_code())
            nodes = [{**node, "inputs": {port: {"file": str(ctx.inputs[source["input"]].resolve())}
                                         if "input" in source else source
                                         for port, source in node["inputs"].items()}}
                     for node in graph]
            request, result = Path(tmp) / "request.json", Path(tmp) / "result.json"
            # Built for this Python, so not for a provider with one of its own.
            paths = app_plugins.package_folders() if self.python() == sys.executable else []
            request.write_text(json.dumps({"packs": code, "nodes": nodes, "out": str(out), "paths": paths,
                                           "result": str(result)}), encoding="utf-8")
            # -I: nothing from the environment or the current folder is imported; -B: no bytecode.
            procs.run([self.python(), "-I", "-B", WORKER, request], ctx.log, cwd=Path(tmp), env=self.environment(),
                      timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
            made = json.loads(result.read_text(encoding="utf-8"))
        kinds = {f"{node['id']}.{port}": kind for node in graph for port, kind in node["kinds"].items()}
        artifacts = {name: out / path for name, path in made.items()}
        said = [p["licence"] for p in packs.values()] + [node["licence"] for node in graph if node.get("licence")]
        return StageOutput(artifacts,
                           kinds={name: kinds[name] + Path(made[name]).suffix.lower() for name in artifacts},
                           licences=[LicenceRecord.from_dict(record) for record in said])


PROVIDERS = (NodeWorker,)
