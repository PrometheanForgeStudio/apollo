"""UniRig (VAST-AI-Research): a second learned auto-rig, for NVIDIA cards.

UniRig's three launch scripts are bash; this calls the Python they call, in its own environment:
skeleton, then skin weights, then both merged onto the mesh. The mesh is prepared and the result
renamed to Apollo's bone names by the same rigger script SkinTokens goes through.

Not proven: Apollo has never run UniRig on an NVIDIA card.
"""

from __future__ import annotations

import sys
from pathlib import Path

from hephaestus import procs
from hephaestus.licensing import LicenceRecord
from hephaestus.providers import Capability, ProviderStatus, Requirements, StageContext, StageOutput
from muse.lib.ai_defaults import autorig_py
from muse.models.kiln_rig.provider import _KilnProvider, _env, finish_rig
from muse.models.unirig import install as setup

SKELETON_TASK = "configs/task/quick_inference_skeleton_articulationxl_ar_256.yaml"
SKIN_TASK = "configs/task/quick_inference_unirig_skin.yaml"
EXTRACT_CONFIG = "configs/data/quick_inference.yaml"
SUFFIXES = "obj,fbx,FBX,dae,glb,gltf,vrm"
FACES = "50000"          # upstream's own default for what the models see
SEED = 12345             # upstream's own default


def _extract(source: Path, npz: Path, force: str) -> list:
    return [setup.python(), "-m", "src.data.extract", f"--config={EXTRACT_CONFIG}",
            f"--require_suffix={SUFFIXES}", f"--force_override={force}", "--num_runs=1", "--id=0",
            "--time=apollo", f"--faces_target_count={FACES}", f"--input={source}", f"--output_dir={npz}"]


def _predict(task: str, source: Path, out: Path, npz: Path, seed: int, *extra: str) -> list:
    return [setup.python(), "run.py", f"--task={task}", f"--seed={seed}", f"--input={source}",
            f"--output={out}", f"--npz_dir={npz}", *extra]


class UniRig(_KilnProvider):
    order = 565          # after SkinTokens, which stays the default learned rig
    id = "unirig"
    name = "UniRig auto-rig (unproven)"
    homepage = "https://github.com/VAST-AI-Research/UniRig"
    install_hint = "Download UniRig on the Models & tools page (about 11 GB)"
    capabilities = [Capability("mesh.rig", "Fit a skeleton and skin weights to a character or an animal (NVIDIA)",
                               inputs={"mesh": "mesh.glb"}, outputs={"mesh": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(os=("linux",), accelerators=("cuda",), min_gpu_memory_gb=8, disk_gb=14,
                                evidence="Unproven: never run by Apollo (no NVIDIA card here). The 8 GB is "
                                         "the figure of Apollo's plan for UniRig, not a measurement")
    licences = [
        LicenceRecord("UniRig code and checkpoints (VAST-AI)", "conditional", code_licence="MIT, with GPL-3.0 parts",
                      weights_licence="MIT", source_url="https://huggingface.co/VAST-AI/UniRig",
                      verified_on="2027-01-01",
                      conditions=["Keep the UniRig MIT notice with anything that redistributes it",
                                  "Its src/model/michelangelo is GPL-3.0: that applies to redistributing "
                                  "the code, which Apollo does not"]),
        LicenceRecord("UniRig training data (Articulation-XL2.0)", "unknown",
                      notes="The data the checkpoints were trained on: its licence has not been checked"),
    ]

    def detect(self) -> ProviderStatus:
        missing = setup.missing()
        script = autorig_py()
        if not script.is_file():
            missing.append(f"{script} is missing: reinstall Apollo")
        return ProviderStatus(not missing, setup.COMMIT[:7], str(setup.engine_dir()), missing,
                              message="" if missing else "UniRig installed (unproven)")

    def run(self, ctx: StageContext) -> StageOutput:
        self._ready()
        source = self._source(ctx).resolve()
        work = (ctx.work_dir / "unirig").resolve()
        if "," in str(work):
            raise RuntimeError(f"UniRig splits its input at commas: {work} has one")
        npz = work / "npz"
        seed = int(ctx.params.get("seed") if ctx.params.get("seed") is not None else SEED)
        mesh, skeleton, weights, raw = (work / n for n in ("skin.glb", "skeleton.fbx", "weights.fbx", "raw.glb"))

        def step(what: str, argv: list, out: Path | None, env: dict, cwd: Path) -> None:
            try:
                procs.run(argv, ctx.log, cwd=cwd, env=env, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
            except procs.ProcessFailed as e:
                raise RuntimeError(f"UniRig: {what} failed; see the log ({e})") from e
            # Upstream prints many of its errors and exits 0: only the file says it worked.
            if out is not None and not out.is_file():
                raise RuntimeError(f"UniRig: {what} wrote no {out.name}; see the log")

        step("preparing the mesh", [sys.executable, autorig_py(), "prep", "--asset", source, "--out", work],
             mesh, _env(), ctx.work_dir)
        env, code = setup.environment(), setup.code_dir()     # its configs are relative to its folder
        # With an absolute input, upstream puts each .npz in a folder beside it, named after the file.
        step("reading the mesh", _extract(mesh, npz, "false"), mesh.with_suffix("") / "raw_data.npz", env, code)
        step("the skeleton", _predict(SKELETON_TASK, mesh, skeleton, npz, seed), skeleton, env, code)
        step("reading the skeleton", _extract(skeleton, npz, "true"),
             skeleton.with_suffix("") / "raw_data.npz", env, code)
        step("the skin weights", _predict(SKIN_TASK, skeleton, weights, npz, seed, "--data_name=raw_data.npz"),
             weights, env, code)
        step("merging", [setup.python(), "-m", "src.inference.merge", f"--require_suffix={SUFFIXES}",
                         "--num_runs=1", "--id=0", f"--source={weights}", f"--target={mesh}", f"--output={raw}"],
             raw, env, code)
        return finish_rig(ctx, source, "unirig", "UniRig", ["--raw", raw])


__all__ = ["UniRig"]


PROVIDERS = (UniRig,)
