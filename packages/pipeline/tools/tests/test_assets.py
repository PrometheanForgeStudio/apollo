"""Provenance contract tests (TESTING.md: provenance layer).

Artifact checksums, parent links, licence combination (worst-of), and unknown-stays-unknown.
Provenance is recorded by the pipeline engine; these tests exercise it end to end with mock
providers and assert the version record carries correct, verifiable provenance.
"""

from __future__ import annotations

import hashlib
import unittest
from pathlib import Path
from tempfile import mkdtemp

from tools.core.assets import Library
from tools.core.hardware import Hardware
from tools.core.licensing import LicenceRecord, combine
from tools.core.pipeline import (
    Pipeline, Stage, StageContext, StageOutput, run,
)
from tools.core.providers import (Capability, Provider, ProviderStatus, Registry,
                                  Requirements)


class LicensingProvider(Provider):
    """Mock provider that attaches a controllable licence record to its output."""

    def __init__(self, pid="prov", installed=True, classification="not-applicable",
                 component="mock"):
        self.id, self.name = pid, pid
        self.kind = "local-process"
        self.homepage = "https://example.com"
        self.remote = False
        self.generative_ai = False
        self.install_hint = ""
        self.capabilities = [
            Capability("mesh.generate.procedural", "mock procedural mesh",
                       inputs={}, outputs={"mesh": "mesh.glb"}),
            Capability("mesh.process", "mock process mesh",
                       inputs={"mesh": "mesh.glb"}, outputs={"mesh": "mesh.glb"}),
        ]
        self.requirements = Requirements()
        self.licences = [LicenceRecord(component, classification,
                                       code_licence="MIT",
                                       source_url="https://example.com",
                                       verified_on="2026-12-20")]
        self._installed = installed

    def detect(self) -> ProviderStatus:
        if self._installed:
            return ProviderStatus(True, "1.0.0", None, message="installed")
        return ProviderStatus(False, missing=["not installed"])

    def run(self, ctx: StageContext) -> StageOutput:
        out = {}
        for name in ("mesh",):
            p = ctx.work_dir / name
            p.write_bytes(b"mesh-bytes")
            out[name] = p
        return StageOutput(out, kinds={"mesh": "mesh.glb"}, model="mock", seed=1)


def make_lib() -> Library:
    return Library(Path(mkdtemp()))


def make_asset(lib: Library):
    asset = lib.create("prov-asset")
    version = lib.new_version(asset["id"], "prop-3d", {"source": "procedural"})
    return asset, version


def hw() -> Hardware:
    return Hardware(os="macos", os_version="27", arch="arm64", cpu="M1", cpu_count=8,
                    memory_gb=16.0, unified_memory=True, accelerators=[])


def reg_with(*providers):
    reg = Registry()
    for p in providers:
        reg.register(p)
    return reg


def pipeline_with(stages):
    return Pipeline(id="p", title="P", category="c", description="d",
                    params=[], main_artifact=f"{stages[-1].id}:mesh",
                    build=lambda params: stages)


def sid(cap, sid, provider, inputs=None, marks=None, optional=False):
    return Stage(id=sid, capability=cap, provider=provider,
                 inputs=inputs or {}, marks=marks, optional=optional)


class ProvenanceChecksumTest(unittest.TestCase):
    def test_artifact_checksum_is_recorded_and_verifiable(self):
        lib = make_lib()
        asset, version = make_asset(lib)
        prov = LicensingProvider(pid="a", classification="commercial-clear")
        reg = reg_with(prov)
        s1 = sid("mesh.generate.procedural", "source", "a", marks="generated")
        rec = run(lib, asset["id"], version["version"],
                  pipeline_with([s1]), reg)
        self.assertEqual(rec["status"], "completed")
        art = rec["artifacts"]["source:mesh"]
        vdir = lib.version_dir(asset["id"], version["version"])
        actual = hashlib.sha256((vdir / art["path"]).read_bytes()).hexdigest()
        self.assertEqual(art["sha256"], actual)
        self.assertEqual(art["bytes"], (vdir / art["path"]).stat().st_size)
        self.assertEqual(art["stage"], "source")
        self.assertEqual(art["provider"], "a")

    def test_parent_links_recorded(self):
        lib = make_lib()
        asset, version = make_asset(lib)
        p1 = LicensingProvider(pid="p1")
        p2 = LicensingProvider(pid="p2")
        reg = reg_with(p1, p2)
        s1 = sid("mesh.generate.procedural", "source", "p1", marks="generated")
        s2 = sid("mesh.process", "process", "p2",
                 inputs={"mesh": "source:mesh"}, marks="processed")
        rec = run(lib, asset["id"], version["version"],
                  pipeline_with([s1, s2]), reg)
        self.assertEqual(rec["status"], "completed")
        self.assertEqual(rec["artifacts"]["process:mesh"]["parents"], ["source:mesh"])


class ProvenanceLicenceTest(unittest.TestCase):
    def test_licence_combination_worst_of(self):
        """stage 2's artefact licence is the worst of stage 2 + stage 1's components."""
        lib = make_lib()
        asset, version = make_asset(lib)
        p1 = LicensingProvider(pid="p1", classification="conditional")
        p2 = LicensingProvider(pid="p2", classification="commercial-clear")
        reg = reg_with(p1, p2)
        s1 = sid("mesh.generate.procedural", "source", "p1", marks="generated")
        s2 = sid("mesh.process", "process", "p2",
                 inputs={"mesh": "source:mesh"}, marks="processed")
        rec = run(lib, asset["id"], version["version"],
                  pipeline_with([s1, s2]), reg)
        lic = rec["artifacts"]["process:mesh"]["licence"]
        self.assertEqual(lic["classification"], "conditional")
        self.assertFalse(lic["blocked"])
        self.assertEqual(len(lic["components"]), 2)

    def test_blocked_licence_combine(self):
        """combine() marks non-commercial/territory-restricted as blocked."""
        summary = combine([
            LicenceRecord("a", "commercial-clear", code_licence="MIT",
                          source_url="https://example.com", verified_on="2026-12-20"),
            LicenceRecord("b", "non-commercial", code_licence="NC",
                          source_url="https://example.com", verified_on="2026-12-20"),
        ])
        self.assertEqual(summary["classification"], "non-commercial")
        self.assertTrue(summary["blocked"])

    def test_unknown_stays_unknown(self):
        """not-applicable + not-applicable -> not-applicable, not blocked."""
        lib = make_lib()
        asset, version = make_asset(lib)
        p1 = LicensingProvider(pid="p1", classification="not-applicable")
        p2 = LicensingProvider(pid="p2", classification="not-applicable")
        reg = reg_with(p1, p2)
        s1 = sid("mesh.generate.procedural", "source", "p1", marks="generated")
        s2 = sid("mesh.process", "process", "p2",
                 inputs={"mesh": "source:mesh"}, marks="processed")
        rec = run(lib, asset["id"], version["version"],
                  pipeline_with([s1, s2]), reg)
        lic = rec["artifacts"]["process:mesh"]["licence"]
        self.assertEqual(lic["classification"], "not-applicable")
        self.assertFalse(lic["blocked"])

    def test_version_level_licence_is_main_artifact_licence(self):
        lib = make_lib()
        asset, version = make_asset(lib)
        prov = LicensingProvider(pid="p", classification="commercial-clear")
        reg = reg_with(prov)
        s1 = sid("mesh.generate.procedural", "source", "p", marks="generated")
        rec = run(lib, asset["id"], version["version"],
                  pipeline_with([s1]), reg)
        self.assertEqual(rec["licence"]["classification"], "commercial-clear")


class ProvenanceRevisionTest(unittest.TestCase):
    def test_revise_records_parent_link_across_versions(self):
        """v0002 (revision of v0001) records parent: v0001."""
        lib = make_lib()
        asset = lib.create("rev-asset")
        v1 = lib.new_version(asset["id"], "prop-3d", {"source": "procedural"})
        v2 = lib.new_version(asset["id"], "prop-3d", {"source": "procedural"},
                             parent=v1["version"])
        got_v2 = lib.get_version(asset["id"], v2["version"])
        self.assertEqual(got_v2["parent"], v1["version"])
        got_v1 = lib.get_version(asset["id"], v1["version"])
        self.assertIsNone(got_v1.get("parent"))


if __name__ == "__main__":
    unittest.main()
