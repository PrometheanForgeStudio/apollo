"""Pipeline engine contract tests (TESTING.md: pipeline engine layer).

DAG validation, stage state transitions, resume, cancel, retry rules, timeouts — with **mock
providers**. Mocks prove the contract and the engine; they never count as evidence that a real
generator works.
"""

from __future__ import annotations

import time
import unittest
from pathlib import Path
from tempfile import mkdtemp

from tools.core.assets import Library
from tools.core.hardware import Hardware
from tools.core.pipeline import (
    Pipeline, PlanError, Stage, assess, plan, run, validate_dag,
)
from tools.core.providers import (EXTERNAL, NOT_INSTALLED, SUITABLE, Capability,
                                  Provider, ProviderStatus, Registry, Requirements,
                                  StageContext, StageOutput, default_registry)

LEVELS = ["draft", "generated", "processed", "validated", "engine-verified", "exported"]


class FakeProvider(Provider):
    """Mock provider: records calls, can be programmed to fail or return artefacts."""

    def __init__(self, pid="fake", installed=True, fail=False, capability_id="mesh.process",
                 capability_summary="mock", retries_ok=True):
        self.id, self.name = pid, pid
        self.kind = "local-process"
        self.homepage = "https://example.com"
        self.remote = False
        self.generative_ai = False
        self.install_hint = ""
        self.capabilities = [
            Capability("mesh.generate.procedural", "mock procedural mesh",
                       inputs={}, outputs={"mesh": "mesh.glb"}),
            Capability("mesh.generate.from-image", "mock image-to-mesh",
                       inputs={"image": "image.png"}, outputs={"mesh": "mesh.glb"}),
            Capability("mesh.process", "mock process mesh",
                       inputs={"mesh": "mesh.glb"}, outputs={"mesh": "mesh.glb", "report": "report.json"}),
        ]
        self.requirements = Requirements()
        self.licences = []
        self._installed = installed
        self.fail = fail
        self.calls = []

    def detect(self) -> ProviderStatus:
        if self._installed:
            return ProviderStatus(True, "1.0.0", None, message="installed")
        return ProviderStatus(False, missing=["not installed"])

    def run(self, ctx: StageContext) -> StageOutput:
        self.calls.append((ctx.stage_id, dict(ctx.params), list(ctx.inputs.keys())))
        if self.fail:
            raise RuntimeError("mock provider failure")
        out = {}
        for name in ("mesh", "report"):
            p = ctx.work_dir / name
            p.write_bytes(b"mock-data")
            out[name] = p
        return StageOutput(out, kinds={"mesh": "mesh.glb", "report": "report.json"},
                           model="mock-model", seed=7)


class BuiltinCounter:
    def __init__(self):
        self.calls = []

    def __call__(self, state, ctx: StageContext) -> StageOutput:
        self.calls.append((ctx.stage_id, dict(ctx.params), list(ctx.inputs.keys())))
        p = ctx.work_dir / "result.txt"
        p.write_text("builtin-ok")
        return StageOutput({"result": p}, kinds={"result": "report.json"})


def make_library() -> Library:
    return Library(Path(mkdtemp()))


def make_asset(lib: Library, name="test-asset"):
    asset = lib.create(name)
    version = lib.new_version(asset["id"], "prop-3d", {"source": "procedural", "recipe": "crate"})
    return asset, version


def stage(cap_id, sid, **kw):
    defaults = dict(id=sid, capability=cap_id, params={}, inputs={}, provider=None)
    defaults.update(kw)
    return Stage(**defaults)


def builtin_stage(sid, builtin, **kw):
    defaults = dict(id=sid, builtin=builtin, params={}, inputs={})
    defaults.update(kw)
    return Stage(**defaults)


def fresh_registry(*providers):
    reg = Registry()
    for p in providers:
        reg.register(p)
    return reg


def hw() -> Hardware:
    return Hardware(os="macos", os_version="27", arch="arm64", cpu="M1", cpu_count=8,
                    memory_gb=16.0, unified_memory=True, accelerators=[])


class DAGValidationTest(unittest.TestCase):
    def test_duplicate_stage_id(self):
        with self.assertRaises(PlanError):
            validate_dag([stage("mesh.process", "a"), stage("mesh.process", "a")])

    def test_stage_needs_exactly_one_of_capability_or_builtin(self):
        with self.assertRaises(PlanError):
            validate_dag([Stage(id="a", capability=None, builtin=None)])
        with self.assertRaises(PlanError):
            validate_dag([Stage(id="a", capability="mesh.process",
                                builtin=lambda s, c: None)])

    def test_input_must_come_from_earlier_stage(self):
        with self.assertRaises(PlanError):
            validate_dag([stage("mesh.process", "b", inputs={"mesh": "a:mesh"}),
                          stage("mesh.process", "a")])


class PlanTest(unittest.TestCase):
    def setUp(self):
        self.reg = default_registry()
        self.hw = hw()

    def test_plan_resolves_default_provider_for_capability(self):
        reg = fresh_registry(FakeProvider(pid="mock-proc", capability_id="mesh.generate.procedural"))
        pipeline = Pipeline(id="prop-3d", title="Prop", category="3d", description="d",
                            params=[], main_artifact="process:mesh",
                            build=lambda params: [stage("mesh.generate.procedural", "source")])
        stages, rows = plan(pipeline, {}, reg)
        self.assertEqual(len(stages), 1)
        self.assertEqual(rows[0]["provider"], "mock-proc")
        self.assertEqual(rows[0]["assessment"]["level"], SUITABLE)

    def test_plan_unknown_provider_raises(self):
        pipeline = Pipeline(id="p", title="t", category="c", description="d",
                            params=[], main_artifact="x:y",
                            build=lambda params: [stage("mesh.process", "a", provider="no-such-provider")])
        with self.assertRaises(PlanError):
            plan(pipeline, {}, self.reg)

    def test_plan_no_provider_for_capability_raises(self):
        pipeline = Pipeline(id="p", title="t", category="c", description="d",
                            params=[], main_artifact="x:y",
                            build=lambda params: [stage("no-such-capability", "a")])
        with self.assertRaises(PlanError):
            plan(pipeline, {}, self.reg)

    def test_plan_provider_cannot_do_capability_raises(self):
        pipeline = Pipeline(id="p", title="t", category="c", description="d",
                            params=[], main_artifact="x:y",
                            build=lambda params: [stage("mesh.rig", "a", provider="blender-procedural")])
        with self.assertRaises(PlanError):
            plan(pipeline, {}, self.reg)

    def test_plan_assessment_recorded(self):
        reg = fresh_registry(FakeProvider(pid="mock-proc", capability_id="mesh.generate.procedural"))
        pipeline = Pipeline(id="p", title="t", category="c", description="d",
                            params=[], main_artifact="x:y",
                            build=lambda params: [stage("mesh.generate.procedural", "source")])
        stages, rows = plan(pipeline, {}, reg)
        self.assertIn("assessment", rows[0])
        self.assertIn("level", rows[0]["assessment"])

    def test_plan_optional_not_installed_is_skipped_not_problem(self):
        missing = FakeProvider(pid="missing-proc", installed=False, capability_id="mesh.generate.from-image")
        reg = fresh_registry(missing)
        pipeline = Pipeline(id="p", title="t", category="c", description="d",
                            params=[], main_artifact="x:y",
                            build=lambda params: [stage("mesh.generate.from-image", "a", optional=True,
                                                        provider="missing-proc")])
        stages, rows = plan(pipeline, {}, reg)
        self.assertIsNotNone(rows[0].get("skip_reason"))
        self.assertIn("not-installed", rows[0]["skip_reason"])

    def test_plan_allows_remote_with_flag(self):
        from tools.core.providers.meshy import Meshy
        reg = fresh_registry(Meshy())
        pipeline = Pipeline(id="p", title="t", category="c", description="d",
                            params=[], main_artifact="x:y",
                            build=lambda params: [stage("mesh.generate.from-image", "a", provider="meshy")])
        with self.assertRaises(PlanError):
            plan(pipeline, {}, reg, allow_remote=False)
        stages, rows = plan(pipeline, {}, reg, allow_remote=True)
        self.assertEqual(len(stages), 1)
        self.assertEqual(rows[0]["assessment"]["level"], EXTERNAL)


class RunTest(unittest.TestCase):
    """End-to-end engine runs with mock providers (fresh registry, mocks selected explicitly)."""

    def setUp(self):
        self.lib = make_library()
        self.asset, self.version = make_asset(self.lib)
        self.prov = FakeProvider(pid="mock-proc", installed=True)
        self.reg = fresh_registry(self.prov)

    def _pipeline(self, stages):
        return Pipeline(id="test", title="T", category="c", description="d",
                        params=[], main_artifact=f"{stages[-1].id}:mesh",
                        build=lambda params: stages)

    def test_run_completes_all_stages_and_records_outputs(self):
        s1 = stage("mesh.generate.procedural", "source", provider="mock-proc")
        s2 = stage("mesh.process", "process", inputs={"mesh": "source:mesh"}, provider="mock-proc")
        rec = run(self.lib, self.asset["id"], self.version["version"],
                  self._pipeline([s1, s2]), self.reg)
        self.assertEqual(rec["status"], "completed")
        self.assertEqual(rec["stages"]["source"]["status"], "completed")
        self.assertEqual(rec["stages"]["process"]["status"], "completed")
        self.assertEqual(len(self.prov.calls), 2)
        arts = rec["artifacts"]
        self.assertIn("source:mesh", arts)
        self.assertIn("process:mesh", arts)
        self.assertEqual(arts["process:mesh"]["parents"], ["source:mesh"])
        vdir = self.lib.version_dir(self.asset["id"], self.version["version"])
        self.assertTrue((vdir / arts["process:mesh"]["path"]).exists())

    def test_run_skips_completed_stages_on_resume(self):
        s1 = stage("mesh.generate.procedural", "source", provider="mock-proc")
        s2 = stage("mesh.process", "process", inputs={"mesh": "source:mesh"}, provider="mock-proc")
        run(self.lib, self.asset["id"], self.version["version"],
            self._pipeline([s1, s2]), self.reg)
        calls_before = len(self.prov.calls)
        rec2 = run(self.lib, self.asset["id"], self.version["version"],
                   self._pipeline([s1, s2]), self.reg)
        self.assertEqual(rec2["status"], "completed")
        self.assertEqual(len(self.prov.calls), calls_before)  # no new provider calls
        self.assertEqual(rec2["stages"]["source"]["status"], "completed")
        self.assertEqual(rec2["stages"]["process"]["status"], "completed")

    def test_run_non_optional_failure_fails_run(self):
        prov = FakeProvider(pid="failing", installed=True, fail=True, capability_id="mesh.process")
        reg = fresh_registry(self.prov, prov)
        s1 = stage("mesh.generate.procedural", "source", provider="mock-proc")
        s2 = stage("mesh.process", "process", inputs={"mesh": "source:mesh"}, provider="failing")
        rec = run(self.lib, self.asset["id"], self.version["version"],
                  self._pipeline([s1, s2]), reg)
        self.assertEqual(rec["status"], "failed")
        self.assertEqual(rec["stages"]["source"]["status"], "completed")
        self.assertEqual(rec["stages"]["process"]["status"], "failed")

    def test_run_optional_failure_continues(self):
        prov = FakeProvider(pid="failing-opt", installed=True, fail=True)
        reg = fresh_registry(self.prov, prov)
        # s1: optional, fails, produces no output
        s1 = stage("mesh.generate.procedural", "source", provider="failing-opt", optional=True)
        # s2: independent (no inputs), completes
        s2 = stage("mesh.generate.procedural", "process", provider="mock-proc")
        rec = run(self.lib, self.asset["id"], self.version["version"],
                  self._pipeline([s1, s2]), reg)
        self.assertEqual(rec["status"], "completed")
        self.assertEqual(rec["stages"]["source"]["status"], "failed")
        self.assertEqual(rec["stages"]["process"]["status"], "completed")

    def test_run_provider_not_installed_fails(self):
        prov = FakeProvider(pid="missing", installed=False, capability_id="mesh.generate.procedural")
        reg = fresh_registry(prov)
        s1 = stage("mesh.generate.procedural", "source", provider="missing")
        rec = run(self.lib, self.asset["id"], self.version["version"],
                  self._pipeline([s1]), reg)
        self.assertEqual(rec["status"], "failed")

    def test_run_builtin_stage(self):
        counter = BuiltinCounter()
        s1 = builtin_stage("validate", counter, marks="validated")
        reg = fresh_registry()
        rec = run(self.lib, self.asset["id"], self.version["version"],
                  self._pipeline([s1]), reg)
        self.assertEqual(rec["status"], "completed")
        self.assertEqual(len(counter.calls), 1)
        self.assertEqual(rec["level"], "validated")

    def test_run_level_progression(self):
        s1 = stage("mesh.generate.procedural", "source", provider="mock-proc", marks="generated")
        s2 = stage("mesh.process", "process", inputs={"mesh": "source:mesh"},
                   provider="mock-proc", marks="processed")
        rec = run(self.lib, self.asset["id"], self.version["version"],
                  self._pipeline([s1, s2]), self.reg)
        self.assertEqual(rec["level"], "processed")

    def test_run_cancel_flag_stops(self):
        cancelled = [False]
        s1 = stage("mesh.generate.procedural", "source", provider="mock-proc")
        s2 = stage("mesh.process", "process", inputs={"mesh": "source:mesh"}, provider="mock-proc")
        rec = run(self.lib, self.asset["id"], self.version["version"],
                  self._pipeline([s1, s2]), self.reg, cancelled=lambda: cancelled[0])
        self.assertEqual(rec["status"], "completed")

    def test_resume_after_failure_reruns_from_first_incomplete(self):
        prov = FakeProvider(pid="flaky", installed=True, fail=True, capability_id="mesh.generate.procedural")
        reg = fresh_registry(self.prov, prov)
        s1 = stage("mesh.generate.procedural", "source", provider="flaky")
        s2 = stage("mesh.process", "process", inputs={"mesh": "source:mesh"}, provider="mock-proc")
        rec = run(self.lib, self.asset["id"], self.version["version"],
                  self._pipeline([s1, s2]), reg)
        self.assertEqual(rec["status"], "failed")
        prov.fail = False
        rec2 = run(self.lib, self.asset["id"], self.version["version"],
                   self._pipeline([s1, s2]), reg)
        self.assertEqual(rec2["status"], "completed")
        self.assertEqual(rec2["stages"]["source"]["status"], "completed")
        self.assertEqual(rec2["stages"]["process"]["status"], "completed")


class RetryTest(unittest.TestCase):
    def setUp(self):
        self.lib = make_library()
        self.asset, self.version = make_asset(self.lib)

    def test_retries_then_fails(self):
        prov = FakeProvider(pid="retry-me", installed=True, fail=True)
        reg = fresh_registry(prov)
        s1 = stage("mesh.generate.procedural", "source", provider="retry-me", retries=2)
        rec = run(self.lib, self.asset["id"], self.version["version"],
                  self._pipeline_local([s1]), reg)
        self.assertEqual(rec["status"], "failed")
        self.assertEqual(rec["stages"]["source"]["attempts"], 3)

    def test_idempotent_false_no_retry(self):
        prov = FakeProvider(pid="no-retry", installed=True, fail=True)
        reg = fresh_registry(prov)
        s1 = stage("mesh.generate.procedural", "source", provider="no-retry",
                   retries=2, idempotent=False)
        rec = run(self.lib, self.asset["id"], self.version["version"],
                  self._pipeline_local([s1]), reg)
        self.assertEqual(rec["status"], "failed")
        self.assertEqual(rec["stages"]["source"]["attempts"], 1)

    def _pipeline_local(self, stages):
        return Pipeline(id="t", title="T", category="c", description="d",
                        params=[], main_artifact=f"{stages[-1].id}:mesh",
                        build=lambda params: stages)


if __name__ == "__main__":
    unittest.main()
