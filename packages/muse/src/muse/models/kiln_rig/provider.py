"""Learned auto-rigging, preset motions, four-legged gaits and text-to-motion, with blender-kiln's
tools, kept in tools/kiln/ (MIT; see NOTICE there for the third-party work inside them).

`autorig.py` runs SkinTokens (VAST-AI) and renames its bones, `presets.py` plays motion clips on
that rig, `quadruped.py` scripts a walk and an idle, and `unimate.py` runs UniMate on any skeleton.
Nothing here installs or downloads anything: that is the Models & tools page.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from muse import glb
from hephaestus import procs
from hephaestus.licensing import LicenceRecord
from hephaestus.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from muse.providers.blender import blender_exe
from muse.lib.ai_defaults import autorig_py

KILN = Path(__file__).resolve().parents[2] / "kiln"
MERGE = Path(__file__).resolve().parents[2] / "blender_scripts" / "merge_clips.py"
# presets.py's CYCLIC: these also get a seamless in-place `_loop` clip.
CYCLIC = ("idle", "walk", "walk_woman", "run", "sneak", "fight_stance")
GAITS = ("idle", "walk")


def catalogue() -> dict[str, dict]:
    """The preset motions: name -> seconds, what it looks like, takes, and whether it can loop."""
    data = json.loads((KILN / "motions" / "presets.json").read_text(encoding="utf-8"))
    out: dict[str, dict] = {}
    for preset in data["presets"]:
        second = preset["id"].endswith("_b")
        name = preset["id"][:-2] if second else preset["id"]
        row = out.setdefault(name, {"seconds": preset["seconds"], "prompt": preset["prompt"], "takes": [],
                                    "cyclic": name in CYCLIC})
        row["takes"].append("B" if second else "A")
    return out


def unimate_home() -> Path:
    """Where UniMate lives, shared with a blender-kiln that installed it (KILN_UNIMATE_HOME)."""
    return Path(os.environ.get("KILN_UNIMATE_HOME", Path.home() / ".cache" / "blender-kiln" / "unimate")).expanduser()


def _env() -> dict:
    env = os.environ.copy()
    exe = blender_exe()
    if exe:
        env["BLENDER"] = exe
    return env


def _said(ctx: StageContext, prefix: str) -> list[str]:
    return [l for l in ctx.log.read_text(errors="replace").splitlines() if l.startswith(prefix)]


def _yes(value) -> bool:
    return value in (True, "yes")


def _names(value) -> list[str]:
    return [n.strip() for n in str(value or "").split(",") if n.strip()]


def finish_rig(ctx: StageContext, source: Path, rigger: str, model: str, extra: list = ()) -> StageOutput:
    """The rigger script on one mesh: kiln's bone names, cleaned weights and its checks. Without
    `extra` it runs SkinTokens; `--raw FILE` takes another rigger's output instead."""
    out_dir = ctx.work_dir / "rig"
    body = ctx.params.get("body") or "humanoid"
    argv = [sys.executable, autorig_py(), "rig", "--asset", source, "--out", out_dir, "--body", body, *extra]
    for flag, value in (("--allow-missing", ctx.params.get("allow_missing")), ("--lids", ctx.params.get("lids"))):
        if _names(value):
            argv += [flag, *_names(value)]
    if ctx.params.get("ears"):
        argv.append(f"--ears={ctx.params['ears']}")       # "=": the numbers may start with a minus
    try:
        procs.run(argv, ctx.log, cwd=ctx.work_dir, env=_env(), timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
    except procs.ProcessFailed as e:
        # The rigger says what is wrong with the model: pass that on, not only the exit code.
        why = _said(ctx, "autorig: FAIL")
        raise RuntimeError(why[-1].removeprefix("autorig: FAIL: ") if why else str(e)) from e
    rigged = out_dir / "character_rigged.glb"
    if not rigged.is_file():
        pose = "standing on four legs, head forward" if body == "quadruped" else "in a T or A pose"
        raise RuntimeError(f"the auto-rigger wrote no rigged GLB; see the log (is the model {pose}?)")
    report = ctx.work_dir / "rig.json"
    lines = _said(ctx, "autorig: {")
    data = json.loads(lines[-1].split("autorig: ", 1)[1]) if lines else {}
    report.write_text(json.dumps({"rig": data}, indent=2))
    return StageOutput({"mesh": rigged, "report": report},
                       kinds={"mesh": "mesh.glb", "report": "report.json"},
                       metadata={"rigger": rigger}, model=model)


class _KilnProvider(Provider):
    kind = "python-worker"
    homepage = "https://github.com/instruktlabs/kiln"
    generative_ai = True
    script = ""

    def detect(self) -> ProviderStatus:
        location = KILN / self.script
        missing = [] if location.is_file() else [f"{location} is missing: reinstall Apollo"]
        if not blender_exe():
            missing.append("Blender not found (set APOLLO_BLENDER)")
        return ProviderStatus(not missing, location=str(location), missing=missing,
                              message="" if missing else f"{self.script} ready")

    def _ready(self) -> ProviderStatus:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        return status

    def _source(self, ctx: StageContext) -> Path:
        source = ctx.work_dir / "character.glb"
        shutil.copy2(ctx.inputs["mesh"], source)
        return source


class SkinTokensRig(_KilnProvider):
    order = 560
    id = "skintokens"
    name = "SkinTokens auto-rig"
    script = "autorig.py"
    install_hint = "Download SkinTokens on the Models & tools page (about 5.6 GB)"
    capabilities = [Capability("mesh.rig", "Fit a skeleton and skin weights to a humanoid in a T or A pose, "
                                           "or to a standing four-legged animal",
                               inputs={"mesh": "mesh.glb"}, outputs={"mesh": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(min_memory_gb=16, recommended_memory_gb=16, disk_gb=6,
                                accelerators=("metal", "cuda", "rocm"),
                                evidence="blender-kiln's measurement: about 7 GB and 35-54 s per mesh on Apple M-series")
    licences = [LicenceRecord("SkinTokens code and checkpoints (VAST-AI)", "conditional", code_licence="MIT",
                              weights_licence="MIT", source_url="https://huggingface.co/VAST-AI/SkinTokens",
                              conditions=["Keep the SkinTokens MIT notice with anything that redistributes it"],
                              verified_on="2026-12-25",
                              notes="Trained on ArticulationXL 2.0, VRoid Hub and ModelsResource (model card); "
                                    "the card states no licence for that data. ModelsResource hosts models "
                                    "taken from existing games")]

    def detect(self) -> ProviderStatus:
        script = autorig_py()
        missing = [] if script.is_file() else [f"{script} is missing"]
        if not blender_exe():
            missing.append("Blender not found (set APOLLO_BLENDER)")
        if not missing:
            check = subprocess.run([sys.executable, str(script), "status", "--quick"],
                                   capture_output=True, text=True, timeout=60)
            if check.returncode:
                missing = ["SkinTokens is not set up: " + self.install_hint]
        return ProviderStatus(not missing, location=str(script), missing=missing,
                              message="" if missing else "SkinTokens ready")

    def run(self, ctx: StageContext) -> StageOutput:
        self._ready()
        return finish_rig(ctx, self._source(ctx), "skintokens", "SkinTokens")


class KilnMotions(_KilnProvider):
    order = 570
    id = "kiln-motions"
    name = "Preset motions (walk, run, jump, dance, ...)"
    script = "presets.py"
    capabilities = [Capability("mesh.animate", "Play preset motion clips on a rig with blender-kiln's bone names",
                               inputs={"mesh": "mesh.glb", "motions": "text"},
                               outputs={"mesh": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(min_memory_gb=4, disk_gb=1, evidence="Blender's own minimums")
    licences = [LicenceRecord(
        "Motion clips made with NVIDIA Kimodo-SOMA-RP-v1.1", "conditional",
        weights_licence="NVIDIA Open Model License", output_terms="NVIDIA claims no ownership of outputs",
        source_url="https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/",
        verified_on="2026-12-25",
        conditions=["Include the notice 'Licensed by NVIDIA Corporation under the NVIDIA Open Model License'"],
        notes="Read as a summary of the page; ask counsel before release")]

    def run(self, ctx: StageContext) -> StageOutput:
        status = self._ready()
        motions = _names(ctx.params.get("motions"))
        if not motions:
            raise ValueError("name at least one motion, e.g. idle,walk,run")
        source = self._source(ctx)
        # A version made before has `walk_full` beside `walk_loop`: give it its own name back, so
        # that a motion asked again replaces it and the others are renamed again below.
        clips = [a.get("name") for a in glb.read(source).animations]
        glb.rename_nodes(source, source, {c: c[:-5] for c in clips if c and c.endswith("_full")}, kind="animations")
        out_dir = ctx.work_dir / "anim"
        argv = [sys.executable, status.location, "animate", "--asset", source, "--motion", ",".join(motions),
                "--out", out_dir, "--speed", str(float(ctx.params.get("speed") or 1)),
                "--take", ctx.params.get("take") or "A"]
        if _yes(ctx.params.get("loop", "yes")):
            argv.append("--loop")
        argv += [f"--{name.replace('_', '-')}" for name in ("stiff_fingers", "calm", "blink")
                 if _yes(ctx.params.get(name))]
        if ctx.params.get("no_fix"):
            argv.append(f"--no-fix={ctx.params['no_fix']}")
        try:
            procs.run(argv, ctx.log, cwd=ctx.work_dir, env=_env(), timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        except procs.ProcessFailed as e:
            why = _said(ctx, "presets:")
            raise RuntimeError(why[-1] if why else str(e)) from e
        animated = out_dir / "character_animated.glb"
        if not animated.is_file():
            raise RuntimeError("no animated GLB was written; see the log")
        # Godot reads a `_loop` suffix as "this clip loops" and drops it, so the one-off take beside
        # it needs a name of its own or the two collide.
        clips = [a.get("name") for a in glb.read(animated).animations]
        once = {name: f"{name}_full" for name in clips if f"{name}_loop" in clips}
        if once:
            glb.rename_nodes(animated, animated, once, kind="animations")
        report = out_dir / "character_animated.measures.json"
        artifacts = {"mesh": animated}
        kinds = {"mesh": "mesh.glb"}
        if report.is_file():
            artifacts["report"], kinds["report"] = report, "report.json"
        return StageOutput(artifacts, kinds=kinds, metadata={"motions": motions}, model="Kimodo-SOMA-RP-v1.1")


class KilnGaits(_KilnProvider):
    order = 580
    id = "kiln-quadruped"
    name = "Four-legged walk and idle"
    script = "quadruped.py"
    generative_ai = False
    capabilities = [Capability("mesh.animate.quadruped", "Scripted walk and idle cycles on a four-legged rig",
                               inputs={"mesh": "mesh.glb", "motions": "text"},
                               outputs={"mesh": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(min_memory_gb=4, disk_gb=1, evidence="Blender's own minimums")
    licences = [LicenceRecord("blender-kiln quadruped.py (scripted cycles)", "not-applicable", code_licence="MIT",
                              source_url="https://github.com/instruktlabs/kiln", verified_on="2026-12-25")]

    def run(self, ctx: StageContext) -> StageOutput:
        status = self._ready()
        motions = _names(ctx.params.get("motions"))
        if not motions or set(motions) - set(GAITS):
            raise ValueError(f"a four-legged rig has these motions: {', '.join(GAITS)}")
        source = self._source(ctx)
        glb.drop_animations(source, source, [n for m in motions for n in (m, f"{m}_loop")])
        out_dir = ctx.work_dir / "anim"
        animated = out_dir / "character_animated.glb"
        report = out_dir / "quadruped-report.json"
        argv = [blender_exe(), "--background", "--factory-startup", "--python-exit-code", "1",
                "--python", status.location, "--", "--asset", source, "--out", out_dir,
                "--motions", ",".join(motions)]
        for flag, name in (("--period", "period"), ("--stride", "stride"), ("--crouch", "crouch"),
                           ("--blink", "lid_blink")):
            if ctx.params.get(name) not in (None, ""):
                argv.append(f"{flag}={ctx.params[name]}")
        try:
            procs.run(argv, ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        except procs.ProcessFailed as e:
            if not report.is_file():      # it exits 1 too when a cycle it wrote fails its own check
                lines = _said(ctx, "quadruped:")
                raise RuntimeError(lines[-1] if lines else str(e)) from e
        if not animated.is_file() or not report.is_file():
            raise RuntimeError("no animated GLB was written; see the log")
        data = json.loads(report.read_text(encoding="utf-8"))
        bent = [name for name, m in data.items() if not m.get("ok")]
        if bent:
            raise RuntimeError(f"the legs lock straight in: {', '.join(bent)}; see the report in the log")
        # Godot loops a clip whose name ends in _loop and drops the suffix.
        glb.rename_nodes(animated, animated, {m: f"{m}_loop" for m in motions}, kind="animations")
        return StageOutput({"mesh": animated, "report": report},
                           kinds={"mesh": "mesh.glb", "report": "report.json"},
                           metadata={"motions": motions,
                                     "walk_speed_m_s": data.get("walk", {}).get("root_speed_m_s")})


def prompts_of(value) -> list[str]:
    return [line.strip() for line in str(value or "").splitlines() if line.strip()]


def clip_name(prompt: str, taken: set[str]) -> str:
    words = re.sub(r"[^a-z0-9]+", " ", prompt.lower()).split()
    if words[:2] == ["an", "object"]:
        words = words[2:]
    base = "_".join(words)[:40].rstrip("_") or "motion"
    name, n = base, 2
    while name in taken:
        name, n = f"{base}_{n}", n + 1
    return name


class UniMate(_KilnProvider):
    order = 590
    id = "unimate"
    name = "UniMate text-to-motion"
    script = "unimate.py"
    opt_in = "unimate"
    install_hint = "Download UniMate on the Models & tools page (about 3.2 GB, non-commercial)"
    capabilities = [Capability("mesh.animate.text", "Motion from a description, on any rig (not a quadruped walk)",
                               inputs={"mesh": "mesh.glb", "prompts": "text"}, outputs={"mesh": "mesh.glb"})]
    requirements = Requirements(min_memory_gb=16, disk_gb=8, accelerators=("metal", "cuda"),
                                os=("macos", "linux"), evidence="blender-kiln's UniMate setup (bash wrapper)")
    licences = [
        LicenceRecord("UniMate code", "conditional", code_licence="MIT",
                      source_url="https://github.com/Friedrich-M/UniMate", verified_on="2026-12-26"),
        LicenceRecord("UniMate checkpoints", "non-commercial", weights_licence="CC-BY-NC-4.0",
                      source_url="https://huggingface.co/Linzhan/UniMate", verified_on="2026-12-26",
                      notes="Do not ship these motions in something you sell")]

    def detect(self) -> ProviderStatus:
        status = super().detect()
        if status.installed and not (unimate_home() / "kiln-install.json").is_file():
            return ProviderStatus(False, location=str(unimate_home()),
                                  missing=["UniMate is not set up: " + self.install_hint])
        return status

    def run(self, ctx: StageContext) -> StageOutput:
        status = self._ready()
        prompts = prompts_of(ctx.params.get("prompts"))
        if not prompts:
            raise ValueError("describe at least one motion, e.g. An object waves.")
        reps = int(ctx.params.get("reps") or 4)
        take = int(ctx.params.get("take") or 1)
        data = Path(ctx.inputs["mesh"]).read_bytes()
        # UniMate keeps its work by file name and reuses it: the name says what is in the file.
        source = ctx.work_dir / f"m{hashlib.sha256(data).hexdigest()[:12]}.glb"
        source.write_bytes(data)
        extra = []
        if ctx.params.get("annotation"):
            labels = ctx.work_dir / "annotation.json"
            labels.write_text(str(ctx.params["annotation"]), encoding="utf-8")
            extra += ["--annotation", labels]
        else:
            extra.append("--no-review")
        for name in ("seed", "cfg"):
            if ctx.params.get(name) not in (None, ""):
                extra.append(f"--{name}={ctx.params[name]}")
        if _yes(ctx.params.get("force")):
            extra.append("--force")
        loop = _yes(ctx.params.get("loop", "yes"))
        picks, samples, names = [], {}, set()
        for n, prompt in enumerate(prompts, 1):
            out_dir = ctx.work_dir / f"text{n}"
            try:
                procs.run([sys.executable, status.location, "animate", "--asset", source, "--prompt", prompt,
                           "--reps", str(reps), "--out", out_dir, *extra, *(["--loop"] if loop else [])],
                          ctx.log, cwd=ctx.work_dir, env=_env(), timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
            except procs.ProcessFailed as e:
                why = [l for l in ctx.log.read_text(errors="replace").splitlines() if "quadruped" in l]
                raise RuntimeError(why[-1] if why else str(e)) from e
            made = sorted((out_dir / "samples").glob("*.glb"))
            if not made:
                raise RuntimeError(f"UniMate made nothing for: {prompt}")
            samples.update({f"sample_{n}_{k}": path for k, path in enumerate(made, 1)})
            loops = sorted(out_dir.glob("*.loop.glb")) if loop else []
            name = clip_name(prompt, names)
            names.add(name)
            picks.append((f"{name}_loop" if loops else name,
                          loops[0] if loops else made[min(max(take, 1), len(made)) - 1]))
        animated = ctx.work_dir / "character_animated.glb"
        procs.run([blender_exe(), "--background", "--factory-startup", "--python-exit-code", "1", "--python", MERGE,
                   "--", ctx.inputs["mesh"], animated, *[f"{name}={path}" for name, path in picks]],
                  ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not animated.is_file():
            raise RuntimeError("no animated GLB was written; see the log")
        return StageOutput({"mesh": animated, **samples},
                           kinds={key: "mesh.glb" for key in ("mesh", *samples)},
                           metadata={"motions": [name for name, _ in picks], "prompts": prompts,
                                     "note": "UniMate puts the rig in a T pose of its own: this version has the "
                                             "described motions only, earlier clips stay in the earlier version. "
                                             "Its checkpoints are CC BY-NC 4.0: non-commercial use only."},
                           model="UniMate")


__all__ = ["SkinTokensRig", "KilnMotions", "KilnGaits", "UniMate", "catalogue"]


PROVIDERS = (SkinTokensRig, KilnMotions, KilnGaits, UniMate)
