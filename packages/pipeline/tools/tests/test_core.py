"""Studio core: licensing, hardware, GLB reader, provider assessment, library, pipeline engine.

Mock providers prove the engine's behaviour; they are not evidence that any real tool works.
The real-tool tests at the bottom run only where Blender and Godot are installed.
"""

import importlib.util
import json
import math
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.core import glb, licensing, storage
from tools.core.approvals import pending_approvals, set_approval
from tools.core.assets import AssetNotFound, Library
from tools.core.hardware import Accelerator, Hardware
from tools.core.licensing import LicenceRecord, combine, worst
from tools.core.pipeline import ParamSpec, Pipeline, PlanError, Stage, run, validate_dag
from tools.core.pipelines.steps.package import package_model
from tools.core.pipelines.steps.engine_verdicts import unreal_verdict


PILLOW = importlib.util.find_spec("PIL") is not None


def run_to_completion(lib, asset_id, version, pipe, reg, log=lambda m: None):
    """Run a pipeline to completion, approving every approval gate it pauses at.

    The reworked engine pauses (`awaiting-approval`) at human approval gates
    instead of failing. Approve each pending gate and resume until done.
    """
    rec = run(lib, asset_id, version, pipe, reg, log=log)
    while rec.get("status") == "awaiting-approval":
        for gate in pending_approvals(rec):
            set_approval(rec, gate["stage_id"], gate.get("when", "before"), "approved", "test approved")
        lib.save_version(rec)
        rec = run(lib, asset_id, version, pipe, reg, log=log)
    return rec
from tools.core.providers import (EXTERNAL, NOT_INSTALLED, OTHER_MACHINE, REDUCED, SUITABLE, UNSUPPORTED, Capability,
                                  Provider, ProviderStatus, Registry, Requirements, StageContext, StageOutput,
                                  assess, default_registry)
from tools.core.providers.pixal3d import Pixal3D


# --- a tiny GLB writer for fixtures ---------------------------------------------------------------

def make_glb(path: Path, positions, indices, *, normals=True, uvs=True, material=True, node=None,
             extra_doc=None, bad_index=False) -> Path:
    pos = b"".join(struct.pack("<3f", *p) for p in positions)
    idx = b"".join(struct.pack("<H", i) for i in indices)
    if bad_index:
        idx = idx[:-2] + struct.pack("<H", 999)
    nrm = b"".join(struct.pack("<3f", 0, 1, 0) for _ in positions)
    uv = b"".join(struct.pack("<2f", 0, 0) for _ in positions)
    pad = lambda b: b + b"\x00" * ((4 - len(b) % 4) % 4)  # noqa: E731
    chunks = [pad(pos), pad(idx)] + ([pad(nrm)] if normals else []) + ([pad(uv)] if uvs else [])
    views, offset = [], 0
    for c in chunks:
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(c)})
        offset += len(c)
    lo = [min(p[i] for p in positions) for i in range(3)]
    hi = [max(p[i] for p in positions) for i in range(3)]
    accessors = [{"bufferView": 0, "componentType": 5126, "count": len(positions), "type": "VEC3", "min": lo, "max": hi},
                 {"bufferView": 1, "componentType": 5123, "count": len(indices), "type": "SCALAR"}]
    attrs = {"POSITION": 0}
    if normals:
        accessors.append({"bufferView": 2, "componentType": 5126, "count": len(positions), "type": "VEC3"})
        attrs["NORMAL"] = len(accessors) - 1
    if uvs:
        accessors.append({"bufferView": len(views) - 1, "componentType": 5126, "count": len(positions), "type": "VEC2"})
        attrs["TEXCOORD_0"] = len(accessors) - 1
    prim = {"attributes": attrs, "indices": 1}
    doc = {"asset": {"version": "2.0", "generator": "apollo-test"}, "buffers": [{"byteLength": offset}],
           "bufferViews": views, "accessors": accessors, "meshes": [{"primitives": [prim]}],
           "nodes": [{"mesh": 0, **(node or {})}], "scenes": [{"nodes": [0]}], "scene": 0}
    if material:
        doc["materials"] = [{"name": "m"}]
        prim["material"] = 0
    doc.update(extra_doc or {})
    js = json.dumps(doc).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    binary = b"".join(chunks)
    out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(binary))
    out += struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(binary), 0x004E4942) + binary
    path.write_bytes(out)
    return path


BOX = [(-0.5, 0, -0.5), (0.5, 0, -0.5), (0.5, 0, 0.5), (-0.5, 0, 0.5), (0, 1, 0)]
BOX_IDX = [0, 1, 4, 1, 2, 4, 2, 3, 4, 3, 0, 4, 0, 2, 1, 0, 3, 2]


class LicensingTest(unittest.TestCase):
    def test_worst_and_unknown_default(self):
        self.assertEqual(worst([]), "unknown")
        self.assertEqual(worst(["commercial-clear", "conditional"]), "conditional")
        self.assertEqual(worst(["commercial-clear", "territory-restricted", "unknown"]), "territory-restricted")

    def test_clear_needs_evidence(self):
        with self.assertRaises(ValueError):
            LicenceRecord("x", "commercial-clear")
        LicenceRecord("x", "commercial-clear", source_url="https://example.com", verified_on="2026-12-18")

    def test_combine(self):
        tool = LicenceRecord("Blender", "not-applicable")
        self.assertEqual(combine([tool])["classification"], "not-applicable")
        self.assertEqual(combine([])["classification"], "unknown")
        mixed = combine([tool, LicenceRecord("w", "conditional", conditions=["Built with X"])])
        self.assertEqual(mixed["classification"], "conditional")
        self.assertEqual(mixed["conditions"], ["Built with X"])
        self.assertTrue(combine([LicenceRecord("h", "territory-restricted")])["blocked"])

    def test_deny_list_names(self):
        self.assertIsNotNone(licensing.check_model_name("tencent/Hunyuan3D-2"))
        self.assertIsNone(licensing.check_model_name("FLUX.2-klein-4B"))
        # models newly added to the deny-list
        blocked = ["bria-rmbg", "rmbg-2", "hy-motion", "AudioX", "tangoflux", "mmaudio", "woosh",
                   "thinksound", "f5-tts", "xtts-v2", "higgs audio", "vibevoice", "indextts",
                   "yue", "momask", "motiongpt", "t2m-gpt", "humanml3d", "kimodo-sMPLX-rp",
                   "gaea community", "tripo free", "meshy free"]
        for name in blocked:
            self.assertIsNotNone(licensing.check_model_name(name), f"{name!r} should be blocked")
        # clear models must not match
        clear = ["FLUX.2-klein-4B", "BiRefNet", "Kokoro-82M", "trellis.cpp", "Pixal3D", "blender"]
        for name in clear:
            self.assertIsNone(licensing.check_model_name(name), f"{name!r} should be clear")


class GlbReaderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_measures_a_simple_mesh(self):
        r = glb.read(make_glb(self.tmp / "a.glb", BOX, BOX_IDX))
        self.assertEqual(r.triangles, 6)
        self.assertEqual(r.vertices, 5)
        self.assertEqual(r.size, [1.0, 1.0, 1.0])
        self.assertEqual(r.errors, [])

    def test_node_transform_moves_bounds(self):
        r = glb.read(make_glb(self.tmp / "b.glb", BOX, BOX_IDX, node={"translation": [0, 2, 0], "scale": [2, 2, 2]}))
        self.assertEqual(r.bounds_min[1], 2.0)
        self.assertEqual(r.size[1], 2.0)

    def test_out_of_range_index_is_an_error(self):
        r = glb.read(make_glb(self.tmp / "c.glb", BOX, BOX_IDX, bad_index=True))
        self.assertTrue(any("index" in e for e in r.errors))

    def test_not_a_glb(self):
        (self.tmp / "d.glb").write_bytes(b"hello world, not a glb at all")
        with self.assertRaises(glb.GlbError):
            glb.read(self.tmp / "d.glb")


class ValidationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_good_prop_passes(self):
        from tools.core.validation import validate_prop_3d
        r = validate_prop_3d(make_glb(self.tmp / "a.glb", BOX, BOX_IDX), {"max_triangles": 100, "target_height_m": 1.0})
        self.assertTrue(r.passed, [c for c in r.checks if c.status == "fail"])

    def test_budget_height_and_external_texture_fail(self):
        from tools.core.validation import validate_prop_3d
        extra = {"images": [{"uri": "albedo.png"}], "textures": [{"source": 0}]}
        r = validate_prop_3d(make_glb(self.tmp / "b.glb", BOX, BOX_IDX, extra_doc=extra),
                             {"max_triangles": 3, "target_height_m": 2.0})
        failed = {c.id for c in r.checks if c.status == "fail" and c.severity == "error"}
        self.assertEqual(failed, {"scale.height", "texture.external"})
        # The budget is a target, not a gate: over it is said, and stops nothing.
        self.assertIn(("mesh.triangles", "warning"), {(c.id, c.severity) for c in r.checks if c.status == "fail"})
        self.assertFalse(r.passed)

    def test_godot_verdict_ignores_exit_code_and_fails_without_imported_files(self):
        from tools.core.validation import validate_godot_import
        # What Godot 4.7.2 leaves after a failed import that still exits 0: no imported scene, errors in the log.
        bad = validate_godot_import({"exit_code": 0, "imported_files": [], "load": {}, "errors": ["ERROR: glTF: invalid header"]}, 1.0)
        self.assertFalse(bad.passed)
        self.assertEqual({c.id for c in bad.checks if c.status == "fail" and c.severity == "error"},
                         {"godot.import", "godot.load", "godot.meshes"})
        good = validate_godot_import({"imported_files": ["asset.glb-1.scn"], "errors": [],
                                      "load": {"loaded": True, "meshes": 1, "aabb": [[-0.5, 0, -0.5, 1, 1, 1]]}}, 1.0)
        self.assertTrue(good.passed, [c for c in good.checks if c.status == "fail"])

    def test_missing_normals_is_a_warning_only(self):
        from tools.core.validation import validate_prop_3d
        r = validate_prop_3d(make_glb(self.tmp / "c.glb", BOX, BOX_IDX, normals=False), {})
        self.assertTrue(r.passed)
        self.assertEqual(r.counts()["warning"], 1)

    @unittest.skipUnless(PILLOW, "Pillow not installed")
    def test_2d_block_size_and_palette(self):
        from PIL import Image
        from tools.core.validation import validate_2d
        img = self.tmp / "sprite.png"
        Image.new("RGBA", (32, 32), (10, 20, 30, 255)).save(img)
        r = validate_2d(img, {"max_colors": 256})
        self.assertTrue(r.passed, [c for c in r.checks if c.status == "fail"])
        ids = {c.id for c in r.checks}
        self.assertIn("image.block-size", ids)
        self.assertIn("image.palette", ids)

    @unittest.skipUnless(PILLOW, "Pillow not installed")
    def test_2d_palette_too_many_colours_fails(self):
        from PIL import Image
        from tools.core.validation import validate_2d
        img = self.tmp / "many.png"
        im = Image.new("RGB", (20, 15))
        for y in range(15):
            for x in range(20):
                im.putpixel((x, y), (x * 12, y * 17, (x * y) % 256))
        im.save(img)
        r = validate_2d(img, {"max_colors": 256})
        pal = [c for c in r.checks if c.id == "image.palette"][0]
        self.assertEqual(pal.status, "fail")
        self.assertFalse(r.passed)

    def test_2d_without_pillow_skips(self):
        from tools.core.validation import validate_2d
        img = self.tmp / "x.png"
        with mock.patch.dict(sys.modules, {"PIL": None, "PIL.Image": None}):
            r = validate_2d(img, {})
        self.assertEqual(r.counts()["skipped"], 1)
        self.assertTrue(r.passed)

    def test_audio_true_peak_and_loudness(self):
        from tools.core.validation import validate_audio
        r = validate_audio(self.tmp / "music.wav", {"target_lufs": -24.0, "loudness_tolerance": 2.0},
                           processing={"loudness": {"true_peak_dbtp": -2.0, "integrated_lufs": -24.0}})
        self.assertTrue(r.passed, [c for c in r.checks if c.status == "fail"])
        ids = {c.id for c in r.checks}
        self.assertIn("audio.true-peak", ids)
        self.assertIn("audio.loudness", ids)

    def test_audio_true_peak_over_limit_fails(self):
        from tools.core.validation import validate_audio
        r = validate_audio(self.tmp / "music.wav", {},
                           processing={"loudness": {"true_peak_dbtp": -0.5}})
        tp = [c for c in r.checks if c.id == "audio.true-peak"][0]
        self.assertEqual(tp.status, "fail")
        self.assertFalse(r.passed)

    def test_unreal_import_validation(self):
        from tools.core.validation import validate_unreal_import
        r = validate_unreal_import({"meshes": 2, "skeletons": 0, "materials": 1, "animations": 3,
                                    "errors": [], "warnings": []})
        self.assertTrue(r.passed, [c for c in r.checks if c.status == "fail"])
        ids = {c.id for c in r.checks}
        self.assertIn("unreal.import", ids)
        self.assertIn("unreal.errors", ids)

    def test_unreal_import_validation_fails_without_meshes(self):
        from tools.core.validation import validate_unreal_import
        r = validate_unreal_import({"meshes": 0, "skeletons": 0, "materials": 0, "animations": 0,
                                    "errors": ["import failed"], "warnings": []})
        tp = [c for c in r.checks if c.id == "unreal.import"][0]
        self.assertEqual(tp.status, "fail")
        self.assertFalse(r.passed)
        errs = [c for c in r.checks if c.id == "unreal.errors"][0]
        self.assertEqual(errs.status, "fail")


def hw(**kw) -> Hardware:
    base = dict(os="macos", os_version="27", arch="arm64", cpu="M1", cpu_count=8, memory_gb=16.0, unified_memory=True,
                accelerators=[Accelerator("metal", "Apple GPU", None, "test")])
    base.update(kw)
    return Hardware(**base)


class FakeProvider(Provider):
    kind = "local-process"
    homepage = "test"
    licences: list = []

    def __init__(self, pid="fake", cap="test.make", req=None, installed=True, behaviour=None, remote=False, licences=None):
        self.id, self.name = pid, pid
        self.capabilities = [Capability(cap, "test")]
        self.requirements = req or Requirements()
        self._installed = installed
        self.behaviour = behaviour or (lambda ctx: None)
        self.remote = remote
        self.licences = licences or []
        self.calls = 0

    def detect(self):
        return ProviderStatus(self._installed, "1", missing=[] if self._installed else ["absent"])

    def run(self, ctx):
        self.calls += 1
        self.behaviour(ctx)
        out = ctx.work_dir / "out.txt"
        out.write_text(f"{self.id} {ctx.params}")
        return StageOutput({"out": out}, kinds={"out": "text"}, seed=ctx.params.get("seed"))


class UnrealFake(Provider):
    kind = "local-process"
    homepage = "test"
    id = "unreal-import"
    name = "unreal-import"
    capabilities = [Capability("engine.import-check.unreal", "test")]
    requirements = Requirements()
    licences: list = []

    def __init__(self, installed=True):
        self._installed = installed

    def detect(self):
        return ProviderStatus(self._installed, "1",
                              missing=[] if self._installed else ["absent"])

    def run(self, ctx):
        rep = ctx.work_dir / "report.json"
        rep.write_text('{"meshes": 1, "skeletons": 0, "materials": 1, "animations": 0, '
                       '"errors": [], "warnings": []}')
        return StageOutput({"report": rep}, kinds={"report": "report.json"})


class AssessTest(unittest.TestCase):
    def test_levels(self):
        h = hw()
        self.assertEqual(assess(FakeProvider(), h, ProviderStatus(True)).level, SUITABLE)
        self.assertEqual(assess(FakeProvider(), h, ProviderStatus(False, missing=["x"])).level, NOT_INSTALLED)
        cuda = FakeProvider(req=Requirements(accelerators=("cuda",)))
        self.assertEqual(assess(cuda, h, ProviderStatus(True)).level, OTHER_MACHINE)
        win_only = FakeProvider(req=Requirements(os=("windows",)))
        self.assertEqual(assess(win_only, h, ProviderStatus(True)).level, OTHER_MACHINE)
        big = FakeProvider(req=Requirements(min_memory_gb=32))
        self.assertEqual(assess(big, h, ProviderStatus(True)).level, OTHER_MACHINE)
        rec = FakeProvider(req=Requirements(recommended_memory_gb=32))
        self.assertEqual(assess(rec, h, ProviderStatus(True)).level, REDUCED)
        self.assertEqual(assess(FakeProvider(remote=True), h, ProviderStatus(True)).level, EXTERNAL)
        blocked = FakeProvider(licences=[LicenceRecord("w", "territory-restricted")])
        self.assertEqual(assess(blocked, h, ProviderStatus(True)).level, UNSUPPORTED)

    def test_nvidia_box_meets_cuda(self):
        h = hw(os="windows", unified_memory=False, accelerators=[Accelerator("cuda", "RTX", 12.0, "nvidia-smi")])
        p = FakeProvider(req=Requirements(accelerators=("cuda",), min_gpu_memory_gb=8))
        self.assertEqual(assess(p, h, ProviderStatus(True)).level, SUITABLE)
        p2 = FakeProvider(req=Requirements(accelerators=("cuda",), min_gpu_memory_gb=24))
        self.assertEqual(assess(p2, h, ProviderStatus(True)).level, OTHER_MACHINE)


class RegistryTest(unittest.TestCase):
    def test_builtins_follow_the_contract(self):
        reg = default_registry()
        ids = [p.id for p in reg.all()]
        self.assertEqual(len(ids), len(set(ids)))
        for p in reg.all():
            self.assertTrue(p.capabilities, p.id)
            self.assertTrue(p.requirements.evidence, f"{p.id} must cite evidence for its requirements")
            for lic in p.licences:
                self.assertIn(lic.classification, licensing.CLASSIFICATIONS)
            status = p.detect()
            self.assertIsInstance(status, ProviderStatus)

    def test_plugins_only_from_env(self):
        from tools.core.plugins import load_plugins
        reg = Registry()
        with mock.patch.dict(os.environ, {"APOLLO_PLUGINS": ""}):
            self.assertEqual(load_plugins(reg), [])
        with mock.patch.dict(os.environ, {"APOLLO_PLUGINS": "no_such_module:Thing"}):
            self.assertEqual(load_plugins(reg), [])


class StorageTest(unittest.TestCase):
    def test_lock_is_exclusive_and_stale_locks_are_taken(self):
        d = Path(tempfile.mkdtemp())
        with storage.FileLock(d / ".lock"):
            with self.assertRaises(storage.Locked):
                with storage.FileLock(d / ".lock"):
                    pass
        # A leftover file is taken over, also when its pid now belongs to a live process.
        for pid in (999999, os.getpid()):
            (d / ".lock").write_text(f"{pid} 0")
            with storage.FileLock(d / ".lock"):
                pass
        self.assertFalse((d / ".lock").exists())

    def test_atomic_write_leaves_no_temp(self):
        d = Path(tempfile.mkdtemp())
        storage.write_json(d / "a.json", {"x": 1})
        self.assertEqual([p.name for p in d.iterdir()], ["a.json"])


def two_stage(provider_a="a", provider_b="b") -> Pipeline:
    def build(p):
        return [Stage("make", capability="test.make", provider=provider_a, params={"seed": p.get("seed")}, marks="generated"),
                Stage("finish", capability="test.finish", provider=provider_b, inputs={"src": "make:out"}, marks="processed",
                      retries=p.get("retries", 0), idempotent=p.get("idempotent", True))]
    return Pipeline("two", "Two", "prop", "test", [ParamSpec("seed", "Seed")], build, "finish:out")


class EngineTest(unittest.TestCase):
    def setUp(self):
        self.lib = Library(Path(tempfile.mkdtemp()))
        self.asset = self.lib.create("Thing")
        self.probe = mock.patch("tools.core.pipeline.planning.probe", return_value=hw())
        self.probe.start()

    def tearDown(self):
        self.probe.stop()

    def registry(self, a=None, b=None):
        reg = Registry()
        reg.register(a or FakeProvider("a", "test.make"))
        reg.register(b or FakeProvider("b", "test.finish"))
        return reg

    def go(self, reg, params=None, pipe=None):
        pipe = pipe or two_stage()
        v = self.lib.new_version(self.asset["id"], pipe.id, params or {"seed": 3})
        return run(self.lib, self.asset["id"], v["version"], pipe, reg, log=lambda m: None)

    def test_completes_with_provenance(self):
        rec = self.go(self.registry())
        self.assertEqual(rec["status"], "completed")
        self.assertEqual(rec["level"], "processed")
        art = rec["artifacts"]["finish:out"]
        self.assertEqual(art["parents"], ["make:out"])
        self.assertEqual(len(art["sha256"]), 64)
        self.assertEqual(rec["artifacts"]["make:out"]["seed"], 3)
        self.assertEqual(rec["licence"]["classification"], "unknown")  # nobody declared anything

    def test_licences_flow_from_parents(self):
        a = FakeProvider("a", "test.make", licences=[LicenceRecord("weights", "conditional", conditions=["credit"])])
        rec = self.go(self.registry(a=a))
        self.assertEqual(rec["artifacts"]["finish:out"]["licence"]["classification"], "conditional")
        self.assertEqual(rec["licence"]["conditions"], ["credit"])

    def test_failure_stops_and_resume_skips_done_stages(self):
        state = {"fail": True}

        def flaky(ctx):
            if state["fail"]:
                raise RuntimeError("boom")
        a, b = FakeProvider("a", "test.make"), FakeProvider("b", "test.finish", behaviour=flaky)
        reg = self.registry(a, b)
        rec = self.go(reg)
        self.assertEqual(rec["status"], "failed")
        self.assertIn("boom", rec["error"])
        self.assertEqual(rec["level"], "generated")
        state["fail"] = False
        rec2 = run(self.lib, self.asset["id"], rec["version"], two_stage(), reg, log=lambda m: None)
        self.assertEqual(rec2["status"], "completed")
        self.assertEqual(a.calls, 1, "the completed stage must not run again")
        self.assertEqual(b.calls, 2)

    def test_changed_output_is_rebuilt_on_resume(self):
        a = FakeProvider("a", "test.make")
        reg = self.registry(a)
        rec = self.go(reg)
        out = self.lib.version_dir(self.asset["id"], rec["version"]) / rec["artifacts"]["make:out"]["path"]
        out.write_text("tampered")
        run(self.lib, self.asset["id"], rec["version"], two_stage(), reg, log=lambda m: None)
        self.assertEqual(a.calls, 2)

    def test_retries_only_when_idempotent(self):
        b = FakeProvider("b", "test.finish", behaviour=lambda ctx: (_ for _ in ()).throw(RuntimeError("x")))
        self.go(self.registry(b=b), {"retries": 2})
        self.assertEqual(b.calls, 3)
        b2 = FakeProvider("b", "test.finish", behaviour=lambda ctx: (_ for _ in ()).throw(RuntimeError("x")))
        self.go(self.registry(b=b2), {"retries": 2, "idempotent": False})
        self.assertEqual(b2.calls, 1)

    def test_cancel_between_stages(self):
        flag = {"on": False}

        def stop(ctx):
            flag["on"] = True
        a = FakeProvider("a", "test.make", behaviour=stop)
        pipe = two_stage()
        v = self.lib.new_version(self.asset["id"], pipe.id, {})
        rec = run(self.lib, self.asset["id"], v["version"], pipe, self.registry(a), cancelled=lambda: flag["on"], log=lambda m: None)
        self.assertEqual(rec["status"], "cancelled")
        self.assertNotIn("finish", {k for k, s in rec["stages"].items() if s.get("status") == "completed"})

    def test_plan_refuses_unusable_providers(self):
        rec = self.go(self.registry(a=FakeProvider("a", "test.make", installed=False)))
        self.assertEqual(rec["status"], "failed")
        self.assertIn("not-installed", rec["error"])
        rec = self.go(self.registry(a=FakeProvider("a", "test.make", remote=True)))
        self.assertIn("allow-remote", rec["error"])

    def test_approval_gate_pauses_then_resumes(self):
        """A stage with approval="before" pauses the run; approving it lets the run finish."""
        def build(p):
            return [Stage("make", capability="test.make", provider="fake-maker", params={"seed": p.get("seed")},
                          marks="generated"),
                    Stage("finish", capability="test.finish", provider="fake-finisher", inputs={"in": "make:out"},
                          marks="processed", approval="before")]
        pipe = Pipeline("prop-3d-approval", "Prop (approval)", "prop", "test",
                        [ParamSpec("seed", "Seed")], build, "finish:out")
        reg = Registry()
        reg.register(FakeProvider("fake-maker", "test.make"))
        reg.register(FakeProvider("fake-finisher", "test.finish"))
        v = self.lib.new_version(self.asset["id"], pipe.id, {"seed": 5})
        rec = run(self.lib, self.asset["id"], v["version"], pipe, reg, log=lambda m: None)
        self.assertEqual(rec["status"], "awaiting-approval")
        self.assertEqual(rec["stages"]["finish"]["status"], "awaiting-approval")
        self.assertEqual(len(pending_approvals(rec)), 1)

        # Rejecting it stops the run.
        set_approval(rec, "finish", "before", "rejected", "not good enough")
        self.lib.save_version(rec)
        rec2 = run(self.lib, self.asset["id"], v["version"], pipe, reg, log=lambda m: None)
        self.assertEqual(rec2["status"], "rejected")
        self.assertEqual(rec2["stages"]["finish"]["status"], "rejected")

        # A fresh run can still be approved and then completed.
        v2 = self.lib.new_version(self.asset["id"], pipe.id, {"seed": 5})
        rec3 = run(self.lib, self.asset["id"], v2["version"], pipe, reg, log=lambda m: None)
        self.assertEqual(rec3["status"], "awaiting-approval")
        set_approval(rec3, "finish", "before", "approved", "looks good")
        self.lib.save_version(rec3)
        rec4 = run(self.lib, self.asset["id"], v2["version"], pipe, reg, log=lambda m: None)
        self.assertEqual(rec4["status"], "completed")
        self.assertEqual(rec4["level"], "processed")
        self.assertEqual(rec4["stages"]["finish"]["status"], "completed")

    def test_remote_opt_in_covers_resuming_past_a_gate(self):
        def build(p):
            return [Stage("make", capability="test.make", provider="a", marks="generated", approval="after"),
                    Stage("finish", capability="test.finish", provider="b", inputs={"in": "make:out"})]
        pipe = Pipeline("remote-gate", "Remote", "prop", "test", [], build, "finish:out")
        reg = self.registry(a=FakeProvider("a", "test.make", remote=True), b=FakeProvider("b", "test.finish"))
        v = self.lib.new_version(self.asset["id"], pipe.id, {})["version"]
        rec = run(self.lib, self.asset["id"], v, pipe, reg, allow_remote=True, log=lambda m: None)
        set_approval(rec, "make", "after", "approved")
        self.lib.save_version(rec)
        rec = run(self.lib, self.asset["id"], v, pipe, reg, log=lambda m: None)
        self.assertEqual(rec["status"], "completed", rec.get("error"))

    def test_approval_after_runs_then_waits_for_outputs(self):
        """approval="after" runs the stage, then waits for consent of its outputs."""
        calls = {"n": 0}
        def build(p):
            return [Stage("make", capability="test.make", provider="fake-maker", params={"seed": p.get("seed")},
                          marks="generated"),
                    Stage("finish", capability="test.finish", provider="fake-finisher", inputs={"in": "make:out"},
                          marks="processed", approval="after")]
        pipe = Pipeline("prop-3d-approval-after", "Prop (approval after)", "prop", "test",
                        [ParamSpec("seed", "Seed")], build, "finish:out")
        reg = Registry()
        reg.register(FakeProvider("fake-maker", "test.make"))
        reg.register(FakeProvider("fake-finisher", "test.finish", behaviour=lambda ctx: calls.__setitem__("n", calls["n"] + 1)))
        v = self.lib.new_version(self.asset["id"], pipe.id, {"seed": 1})
        rec = run(self.lib, self.asset["id"], v["version"], pipe, reg, log=lambda m: None)
        self.assertEqual(rec["status"], "awaiting-approval")
        self.assertEqual(rec["stages"]["finish"]["status"], "awaiting-approval")
        # Outputs were recorded even though we are waiting on the gate.
        self.assertIn("finish:out", rec["artifacts"])
        # Approving the gate marks the stage completed without re-running it.
        set_approval(rec, "finish", "after", "approved", "ok")
        self.lib.save_version(rec)
        rec2 = run(self.lib, self.asset["id"], v["version"], pipe, reg, log=lambda m: None)
        self.assertEqual(rec2["status"], "completed")
        self.assertEqual(rec2["level"], "processed")
        self.assertEqual(rec2["stages"]["finish"]["status"], "completed")
        self.assertEqual(calls["n"], 1, "the finished stage must not run again after approval")

    def test_unreal_engine_stage_runs_with_fake_provider(self):
        def build(p):
            return [Stage("make", capability="test.make", provider="fake-maker", params={"seed": p.get("seed")},
                          marks="generated"),
                    Stage("engine-import", capability="engine.import-check.unreal", provider="unreal-import",
                          title="Import into Unreal", inputs={"mesh": "make:out"}, optional=True),
                    Stage("engine-check", builtin=unreal_verdict, title="Check the Unreal import", marks="engine-verified",
                          inputs={"unreal": "engine-import:report", "mesh": "make:out"}, optional=True),
                    Stage("package", builtin=package_model, title="Package", marks="exported", params={"main": "make:out"})]
        pipe = Pipeline("prop-3d-unreal", "Prop (unreal)", "prop", "test",
                        [ParamSpec("seed", "Seed"), ParamSpec("engine", "Engine", "choice", "unreal",
                                   ("godot", "unreal", "unity", "generic"))], build, "make:out")
        reg = Registry()
        reg.register(FakeProvider("fake-maker", "test.make", behaviour=lambda ctx: None))
        reg.register(UnrealFake())
        v = self.lib.new_version(self.asset["id"], pipe.id, {"seed": 3, "engine": "unreal"})
        rec = run(self.lib, self.asset["id"], v["version"], pipe, reg, log=lambda m: None)
        self.assertEqual(rec["status"], "completed", rec.get("error"))
        self.assertEqual(rec["level"], "exported")
        self.assertEqual(rec["engine_validation"]["engine"], "unreal")
        self.assertTrue(rec["engine_validation"]["passed"], rec["engine_validation"]["counts"])

    def test_dag_checks(self):
        with self.assertRaises(PlanError):
            validate_dag([Stage("x", capability="c", inputs={"i": "later:out"}), Stage("later", capability="c")])
        with self.assertRaises(PlanError):
            validate_dag([Stage("x", capability="c"), Stage("x", capability="c")])

    def test_library_ids_cannot_escape(self):
        with self.assertRaises(KeyError):
            self.lib.get("../../etc")


BLENDER = default_registry().get("blender-procedural").detect().installed
GODOT = default_registry().get("godot-import").detect().installed


@unittest.skipUnless(BLENDER, "Blender not installed")
class RealProp3dTest(unittest.TestCase):
    """End to end with real Blender (and Godot when present). Takes ~10 s."""

    def test_crate_pipeline(self):
        from tools.core import pipelines
        lib = Library(Path(tempfile.mkdtemp()))
        asset = lib.create("Test crate")
        v = lib.new_version(asset["id"], "prop-3d", {"source": "procedural", "recipe": "crate", "seed": 3,
                                                     "target_height_m": "0.75", "max_triangles": "5000", "name": "Test crate"})
        rec = run_to_completion(lib, asset["id"], v["version"], pipelines.get("prop-3d"), default_registry(),
                                log=lambda m: None)
        self.assertEqual(rec["status"], "completed", rec.get("error"))
        self.assertTrue(rec["validation"]["passed"])
        self.assertEqual(rec["level"], "engine-verified" if not rec["exported"] else rec["level"])
        self.assertEqual(rec["level"], "exported" if GODOT else "validated")
        self.assertEqual(rec["licence"]["classification"], "not-applicable")
        pkg = lib.asset_dir(asset["id"]) / "exports" / "godot" / v["version"] / "test-crate"
        self.assertTrue((pkg / "test-crate.glb").exists())
        self.assertTrue((pkg / "LICENSES.md").exists())
        manifest = json.loads((pkg / "test-crate.asset-manifest.json").read_text())
        self.assertEqual(manifest["artifacts"]["process:mesh"]["sha256"], storage.sha256(pkg / "test-crate.glb"))


@unittest.skipUnless(BLENDER, "Blender not installed")
class RealPreviewThumbnailTest(unittest.TestCase):
    """The preview stage must render the mesh, not an empty frame (camera looking away => alpha 0)."""

    @unittest.skipUnless(PILLOW, "Pillow not installed")
    def test_preview_has_visible_pixels(self):
        from PIL import Image
        from tools.core import pipelines

        tmp = Path(tempfile.mkdtemp())
        lib = Library(tmp)
        asset = lib.create("Preview test", category="prop")
        v = lib.new_version(asset["id"], "prop-3d", {"source": "procedural", "recipe": "crate", "seed": 3,
                                                    "target_height_m": "1.0", "max_triangles": "5000"})
        rec = run_to_completion(lib, asset["id"], v["version"], pipelines.get("prop-3d"), default_registry(),
                                log=lambda m: None)
        self.assertEqual(rec["status"], "completed", rec.get("error"))
        # The preview stage ran and recorded a PNG.
        self.assertEqual(rec["stages"]["preview"]["status"], "completed")
        art = rec["artifacts"]["preview:png"]
        self.assertIn("preview", art["stage"])
        png = lib.version_dir(asset["id"], v["version"]) / art["path"]
        # What the bug produced: fully transparent (alpha == 0 everywhere).
        img = Image.open(png).convert("RGBA")
        import numpy as np
        a = np.array(img)
        self.assertEqual(img.size[0], 512)
        visible = float((a[..., 3] > 0).mean())
        self.assertGreater(visible, 0.05, f"preview is mostly transparent ({visible:.3%}); camera likely looks away from the mesh")
        self.assertGreaterEqual(float(a[..., 3].max()), 255, "no fully opaque pixels; lighting/mesh missing")


class DeleteTest(unittest.TestCase):
    def setUp(self):
        self.lib = Library(Path(tempfile.mkdtemp()))
        self.asset = self.lib.create("To delete")
        self.lib.new_version(self.asset["id"], "prop-3d", {"recipe": "crate"})
        self.lib.new_version(self.asset["id"], "prop-3d", {"recipe": "barrel"})

    def test_delete_removes_asset_and_all_versions(self):
        self.lib.delete(self.asset["id"])
        self.assertFalse((self.lib.root / self.asset["id"]).exists())
        with self.assertRaises(AssetNotFound):
            self.lib.get(self.asset["id"])

    def test_delete_unknown_asset_raises(self):
        with self.assertRaises(AssetNotFound):
            self.lib.delete("no-such-asset")

    def test_delete_rejects_escaping_ids(self):
        with self.assertRaises(AssetNotFound):
            self.lib.delete("../../etc")

class InterruptedTest(unittest.TestCase):
    """A version whose lock owner process is gone was interrupted, not still running."""

    def setUp(self):
        self.lib = Library(Path(tempfile.mkdtemp()))
        self.asset = self.lib.create("Interrupted")
        self.version = self.lib.new_version(self.asset["id"], "prop-3d", {"recipe": "crate"})["version"]

    def _lock(self, pid: str):
        (self.lib.version_dir(self.asset["id"], self.version) / ".lock").write_text(f"{pid} 0")

    def test_no_lock_is_not_interrupted(self):
        self.assertFalse(self.lib.interrupted(self.asset["id"], self.version))

    def test_dead_lock_owner_is_interrupted(self):
        self._lock("999999999")  # a pid that is not running
        self.assertTrue(self.lib.interrupted(self.asset["id"], self.version))

    def test_live_lock_owner_is_not_interrupted(self):
        import subprocess
        lock = self.lib.version_dir(self.asset["id"], self.version) / ".lock"
        code = ("import sys, time; from pathlib import Path; from tools.core.storage import FileLock\n"
                "with FileLock(Path(sys.argv[1])):\n    print('held', flush=True); time.sleep(30)")
        holder = subprocess.Popen([sys.executable, "-c", code, str(lock)], stdout=subprocess.PIPE,
                                  cwd=Path(__file__).resolve().parents[2])
        try:
            self.assertEqual(holder.stdout.readline().strip(), b"held")
            self.assertFalse(self.lib.interrupted(self.asset["id"], self.version))
            with self.assertRaises(storage.Locked):
                with storage.FileLock(lock):
                    pass
        finally:
            holder.kill()
            holder.wait()
            holder.stdout.close()
        self.assertTrue(self.lib.interrupted(self.asset["id"], self.version))  # killed, lock dropped
        with storage.FileLock(lock):
            pass

    def test_broken_lock_is_not_interrupted(self):
        (self.lib.version_dir(self.asset["id"], self.version) / ".lock").write_text("not a pid")
        self.assertFalse(self.lib.interrupted(self.asset["id"], self.version))

    def test_summary_reports_interrupted_latest(self):
        (self.lib.version_dir(self.asset["id"], self.version) / ".lock").write_text("999999999 0")
        summary = self.lib.summary(self.asset["id"])
        self.assertTrue(summary["latest_version"]["interrupted"])
        self.assertEqual(summary["latest_version"]["status"], "planned")


class CharacterValidationTest(unittest.TestCase):
    """character-3d profile: rigged meshes pass, unrigged meshes fail."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def _make_mesh(self, name: str, skinned: bool) -> Path:
        """A single-triangle mesh; skinned gets one skin + skin attributes."""
        path = self.tmp / f"{name}.glb"
        positions = [(-0.5, 0, -0.5), (0.5, 0, -0.5), (0, 1, 0)]
        indices = [0, 1, 2]
        attrs = {"POSITION": 0}
        extra = {}
        if skinned:
            extra["skins"] = [{"joints": [0], "skeleton": 0, "name": "skin"}]
            extra["nodes"] = [{"mesh": 0, "skin": 0, "name": "character"}]
        make_glb(path, positions, indices, extra_doc=extra)
        return path

    def test_rigged_character_passes(self):
        from tools.core import validation
        path = self._make_mesh("rigged", skinned=True)
        report = validation.validate_character_3d(path, {"max_triangles": 20000, "max_texture_px": 2048})
        self.assertTrue(report.passed, report.to_dict())
        skin = [c for c in report.checks if c.id == "skin.present"][0]
        self.assertEqual(skin.status, "pass")
        self.assertEqual(skin.measured, 1)

    def test_unrigged_character_fails(self):
        from tools.core import validation
        path = self._make_mesh("unrigged", skinned=False)
        report = validation.validate_character_3d(path, {"max_triangles": 20000, "max_texture_px": 2048})
        self.assertFalse(report.passed, report.to_dict())
        skin = [c for c in report.checks if c.id == "skin.present"][0]
        self.assertEqual(skin.status, "fail")


BLENDER = default_registry().get("blender-procedural").detect().installed


@unittest.skipUnless(BLENDER, "Blender not installed")
class RealCharacterRigTest(unittest.TestCase):
    """End to end: import a mesh, rig it with Blender Rigify, package it. Takes ~10 s."""

    def test_character_pipeline(self):
        from tools.core import pipelines
        lib = Library(Path(tempfile.mkdtemp()))
        asset = lib.create("Test character", category="character")
        mesh = make_glb(Path(tempfile.mkdtemp()) / "char.glb", BOX, BOX_IDX)
        v = lib.new_version(asset["id"], "character-3d", {"path": str(mesh), "seed": 3,
                                                         "target_height_m": "1.8", "max_triangles": "5000",
                                                         "name": "Test character"})["version"]
        rec = run_to_completion(lib, asset["id"], v, pipelines.get("character-3d"), default_registry())
        self.assertEqual(rec["status"], "completed", rec.get("error"))
        self.assertTrue(rec["validation"]["passed"], rec.get("validation"))
        self.assertEqual(rec["level"], "exported")
        rig_report = rec["stages"]["rig"]["metadata"]
        self.assertGreater(rig_report["rig_bones"], 0)
        pkg = lib.asset_dir(asset["id"]) / "exports" / "godot" / v / "test-character"
        self.assertTrue((pkg / "test-character.glb").exists())
        self.assertTrue((pkg / "LICENSES.md").exists())


def broken_cube(path: Path, n: int = 40) -> Path:
    """A heavy cube whose faces are n x n grids, with fins that make some edges join three faces,
    standing away from the origin: what image-to-3D output looks like to the processor."""
    points: dict = {}
    indices: list[int] = []

    def vertex(p):
        return points.setdefault(tuple(round(c, 6) for c in p), len(points))

    for axis in range(3):
        for side in (0.0, 1.0):
            def at(i, j):
                p = [i / n, j / n]
                p.insert(axis, side)
                return vertex((p[0] + 2, p[1] + 3, p[2]))
            for i in range(n):
                for j in range(n):
                    a, b, c, d = at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)
                    indices += [a, b, c, a, c, d] if (side == 1.0) != (axis == 1) else [a, c, b, a, d, c]
    for i in range(n - 1):
        indices += [vertex((2 + i / n, 3 + 0.5, 1)), vertex((2 + (i + 1) / n, 3 + 0.5, 1)),
                    vertex((2 + i / n, 3 + 0.5, 1.02))]
    return make_glb(path, list(points), indices)


class TierBudgetTest(unittest.TestCase):
    """The triangle budget comes from the asset's detail tier unless somebody typed one."""

    def run_params(self, given=None, carried=None, pipeline="prop-3d", **asset):
        from tools.core import pipelines
        return pipelines.run_params(pipeline, carried or {}, given or {}, {"category": "prop", **asset})

    def test_the_tier_fills_an_empty_budget(self):
        got = self.run_params({"max_triangles": ""}, tier="lightweight")
        self.assertEqual((got["max_triangles"], got["budget_from_tier"]), ("1500", "lightweight"))
        self.assertEqual(self.run_params(tier="balanced", category="character",
                                         pipeline="character-3d")["max_triangles"], "20000")

    def test_a_typed_budget_wins(self):
        got = self.run_params({"max_triangles": "9000"}, tier="lightweight")
        self.assertEqual(got, {"max_triangles": "9000"})

    def test_left_alone(self):
        self.assertEqual(self.run_params(), {})
        self.assertEqual(self.run_params(tier="lightweight", target="print"), {})
        self.assertEqual(self.run_params(tier="lightweight", pipeline="change-3d"), {})

    def test_a_new_version_asks_the_tier_again(self):
        first = self.run_params(tier="lightweight")
        self.assertEqual(self.run_params(carried=first, tier="detailed")["max_triangles"], "15000")
        self.assertEqual(self.run_params(carried=first), {})
        self.assertEqual(self.run_params(carried={"max_triangles": "7000"}, tier="detailed"),
                         {"max_triangles": "7000"})

    def test_a_spot_fix_keeps_the_budget_of_its_mesh(self):
        first = self.run_params(tier="detailed")
        got = self.run_params({"fix_version": "v0001"}, carried=first, tier="lightweight")
        self.assertEqual(got["max_triangles"], "15000")


class MobileTargetTest(unittest.TestCase):
    def test_the_limits_are_advice_about_triangles_and_textures(self):
        from types import SimpleNamespace

        from tools.core import quality
        from tools.core.validation import Report

        def checks(triangles, pixels, target="mobile"):
            report = Report("prop-3d", "x")
            image = SimpleNamespace(name="skin", index=0, width=pixels, height=pixels, mime="image/png")
            quality.advise_target(report, SimpleNamespace(triangles=triangles, images=[image]), target)
            self.assertTrue(report.passed)       # never a gate
            return {c.id: c.status for c in report.checks}

        self.assertEqual(checks(5000, 1024), {"mobile.triangles": "pass", "mobile.textures": "pass"})
        self.assertEqual(checks(5001, 2048), {"mobile.triangles": "fail", "mobile.textures": "fail"})
        self.assertEqual(checks(5001, 2048, "desktop"), {})


@unittest.skipUnless(BLENDER, "Blender not installed")
class RealRebuildTest(unittest.TestCase):
    """A heavy broken mesh is rebuilt within budget, placed on the ground and carried to export."""

    def test_broken_import_is_rebuilt(self):
        from tools.core import pipelines
        tmp = Path(tempfile.mkdtemp())
        lib = Library(tmp)
        asset = lib.create("Broken cube")
        v = lib.new_version(asset["id"], "prop-3d", {
            "source": "import", "path": str(broken_cube(tmp / "cube.glb")), "max_triangles": 1000,
            "target_height_m": 2, "max_texture_px": 256, "name": "Broken cube"})["version"]
        rec = run_to_completion(lib, asset["id"], v, pipelines.get("prop-3d"), default_registry())
        self.assertEqual(rec["status"], "completed", rec.get("error"))
        self.assertTrue(any("rebuilt" in a for a in rec["stages"]["process"]["metadata"]["actions"]))
        report = json.loads((lib.version_dir(asset["id"], v) / rec["validation"]["report"]).read_text())
        self.assertEqual([c["id"] for c in report["checks"] if c["status"] == "fail"], [])
        self.assertTrue(rec["exported"])


def tilted_box(path: Path, yaw: float, pitch: float, roll: float) -> Path:
    """A 1 wide, 2 tall, 0.6 deep box (glTF: Y is up), turned by yaw and then leaned over."""
    def turn(p, axis, degrees):
        i, j = [k for k in range(3) if k != axis]
        c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
        q = list(p)
        q[i], q[j] = c * p[i] - s * p[j], s * p[i] + c * p[j]
        return tuple(q)

    corners = [turn(turn(turn((x, y, z), 1, yaw), 0, pitch), 2, roll)
               for x in (-0.5, 0.5) for y in (0.0, 2.0) for z in (-0.3, 0.3)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    indices = [v for a, b, c, d in faces for v in (a, b, c, a, c, d)]
    return make_glb(path, corners, indices)


@unittest.skipUnless(BLENDER, "Blender not installed")
class RealUprightTest(unittest.TestCase):
    def process(self, mesh: Path, upright: bool = True) -> tuple[bool, float]:
        """(did it turn the model, its height) after the real processing step."""
        work = Path(tempfile.mkdtemp())
        ctx = StageContext("process", "mesh.process", work, {"mesh": mesh}, {"upright": upright},
                           work / "log.txt", lambda: False, 600)
        out = default_registry().get("blender-process").run(ctx)
        turned = any("upright" in a for a in out.metadata["actions"])
        return turned, out.metadata["after"]["size_m"][2]  # Blender: Z is up

    def test_a_leaning_box_stands_whatever_way_it_faces(self):
        tmp = Path(tempfile.mkdtemp())
        for yaw, pitch, roll in ((0, 25, 0), (35, -20, 12), (45, 15, -18)):
            with self.subTest(yaw=yaw, pitch=pitch, roll=roll):
                turned, height = self.process(tilted_box(tmp / "box.glb", yaw, pitch, roll))
                self.assertTrue(turned)
                self.assertAlmostEqual(height, 2.0, delta=0.02)

    def test_a_standing_box_is_left_alone(self):
        tmp = Path(tempfile.mkdtemp())
        self.assertEqual(self.process(tilted_box(tmp / "box.glb", 30, 0, 0))[0], False)
        self.assertEqual(self.process(tilted_box(tmp / "box.glb", 0, 25, 0), upright=False)[0], False)

    def test_a_brief_is_approved_as_concept_then_views_before_the_mesh(self):
        from tools.core import pipelines

        def build(**params):
            return {s.id: s for s in pipelines.get("prop-3d-from-brief").build({"name": "x", **params})}

        with mock.patch.object(Pixal3D, "detect", return_value=ProviderStatus(False)):
            stages = build()
            single = build(views="none")
        self.assertEqual("after", stages["concept"].approval)
        self.assertEqual("before", stages["source"].approval)
        self.assertEqual({"image", "back", "right"}, set(stages["source"].inputs))
        # The concept may be at any angle: it is only the reference for the front the others start from.
        self.assertEqual("cutout:image", stages["front"].inputs["image"])
        for view in ("back", "right"):
            self.assertEqual("front-cutout:image", stages[view].inputs["image"])
        self.assertEqual("front-cutout:image", stages["source"].inputs["image"])
        self.assertNotIn("front", single)
        self.assertEqual("after", single["concept"].approval)
        self.assertIsNone(single["source"].approval)
        self.assertEqual(["image"], list(single["source"].inputs))

    def test_only_generated_models_are_straightened_unless_asked(self):
        from tools.core import pipelines

        def upright(pipeline, **params):
            stages = pipelines.get(pipeline).build({"name": "x", "path": "a.glb", "image": "a.png", **params})
            return next(s for s in stages if s.id == "process").params["upright"]

        self.assertTrue(upright("prop-3d", source="image"))
        self.assertTrue(upright("prop-3d-from-brief", brief="crate"))
        self.assertFalse(upright("prop-3d", source="import"))
        self.assertTrue(upright("prop-3d", source="import", upright="yes"))
        self.assertFalse(upright("prop-3d", source="image", upright="no"))


if __name__ == "__main__":
    unittest.main()
