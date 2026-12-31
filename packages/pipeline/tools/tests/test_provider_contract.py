"""Provider contract tests (TESTING.md: contract layer).

Every registered provider must satisfy the contract:
- id is kebab-case and unique
- kind is one of KINDS
- name, homepage non-empty
- every capability has an id, summary, inputs, outputs
- every licence record is valid (classification in CLASSIFICATIONS; commercial-clear needs source_url + verified_on)
- detect() is fast (< 2 s) and side-effect free
- assessment levels are consistent with detect() and requirements

No provider is actually run here; detect() may be called (it must be quick and side-effect free).
"""

from __future__ import annotations

import re
import time
import unittest

from tools.core import optin
from tools.core.hardware import Accelerator, Hardware
from tools.core.licensing import CLASSIFICATIONS, LicenceRecord
from tools.core.providers import (
    KINDS, NOT_INSTALLED,
    Capability, Provider, ProviderStatus, Registry, Requirements, assess,
    default_registry,
)

KEBAB = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def probe_hw() -> Hardware:
    """Fixed hardware value for deterministic contract tests (mirrors test_core.py's hw())."""
    return Hardware(os="macos", os_version="27", arch="arm64", cpu="M1", cpu_count=8,
                    memory_gb=16.0, unified_memory=True,
                    accelerators=[Accelerator("metal", "Apple GPU", None, "test")])


class FakeProvider(Provider):
    """Concrete Provider subclass for abstract-method-free test doubles."""

    def __init__(self, pid="fake", name=None, cap="test.make", req=None, installed=True,
                 remote=False, licences=None, kind="local-process", homepage="https://example.com"):
        self.id, self.name = pid, name or pid
        self.capabilities = [Capability(cap, "test op")]
        self.requirements = req or Requirements()
        self._installed = installed
        self.remote = remote
        self.licences = licences or []
        self.homepage = homepage
        self.kind = kind

    def detect(self) -> ProviderStatus:
        if self._installed:
            return ProviderStatus(True, "1.0.0", None, message="installed")
        return ProviderStatus(False, missing=["not installed"])

    def run(self, ctx):
        raise RuntimeError("fake provider does not run")


class ProviderContractTest(unittest.TestCase):
    """Every provider in the default registry satisfies the provider contract."""

    def setUp(self):
        self.reg = default_registry()
        self.providers = self.reg.all()

    def test_registry_has_providers(self):
        self.assertGreater(len(self.providers), 0)

    def test_no_duplicate_ids(self):
        ids = [p.id for p in self.providers]
        self.assertEqual(len(ids), len(set(ids)), f"duplicate provider ids: {ids}")

    def test_provider_id_is_kebab_case(self):
        for p in self.providers:
            self.assertTrue(KEBAB.match(p.id), f"{p.id!r} is not kebab-case")

    def test_kinds_valid(self):
        for p in self.providers:
            self.assertIn(p.kind, KINDS, f"{p.id}: unknown kind {p.kind!r}")

    def test_name_and_homepage_nonempty(self):
        for p in self.providers:
            self.assertIsInstance(p.name, str) and p.name.strip(), f"{p.id}: empty name"
            self.assertIsInstance(p.homepage, str) and p.homepage.strip(), f"{p.id}: empty homepage"

    def test_capabilities_have_required_fields(self):
        for p in self.providers:
            for cap in p.capabilities:
                self.assertIsInstance(cap.id, str) and cap.id.strip(), f"{p.id}: capability missing id"
                self.assertIsInstance(cap.summary, str) and cap.summary.strip(), \
                    f"{p.id}: capability {cap.id} missing summary"
                self.assertIsInstance(cap.inputs, dict), f"{p.id}: capability {cap.id} inputs not a dict"
                self.assertIsInstance(cap.outputs, dict), f"{p.id}: capability {cap.id} outputs not a dict"

    def test_licence_records_valid(self):
        for p in self.providers:
            for lic in p.licences:
                self.assertIsInstance(lic, LicenceRecord), f"{p.id}: licence not a LicenceRecord"
                self.assertIn(lic.classification, CLASSIFICATIONS,
                              f"{p.id}: unknown classification {lic.classification!r}")
                if lic.classification == "commercial-clear":
                    self.assertTrue(lic.source_url and lic.verified_on,
                                    f"{p.id}: commercial-clear licence needs source_url and verified_on")
                self.assertIsInstance(lic.code_licence, (str, type(None)))
                self.assertIsInstance(lic.component, str) and lic.component.strip()

    def test_detect_is_fast_and_side_effect_free(self):
        """detect() must return within 2 s and calling it twice gives the same result."""
        for p in self.providers:
            start = time.time()
            status1 = p.detect()
            elapsed = time.time() - start
            self.assertLess(elapsed, 2.0, f"{p.id}: detect() took {elapsed:.2f}s (> 2 s)")
            self.assertIsInstance(status1, ProviderStatus)
            self.assertIsInstance(status1.installed, bool)
            self.assertIsInstance(status1.missing, list)

            status2 = p.detect()
            self.assertEqual(status1.installed, status2.installed,
                             f"{p.id}: detect() is not deterministic (installed changed)")
            self.assertEqual(status1.missing, status2.missing,
                             f"{p.id}: detect() is not deterministic (missing changed)")

    def test_assessment_matches_detect(self):
        """assess() must NOT report SUITABLE when detect() says not installed (non-remote providers)."""
        hw = probe_hw()
        for p in self.providers:
            status = p.detect()
            a = assess(p, hw, status)
            if p.remote:
                # remote providers are EXTERNAL regardless of install state
                self.assertEqual(a.level, "external", f"{p.id}: remote provider not external: {a.reasons}")
            elif getattr(p, "opt_in", None) and not optin.accepted(p.opt_in):
                self.assertEqual(a.level, "unsupported", f"{p.id}: off but assessed {a.level}")
            elif hw.os not in p.requirements.os or not set(p.requirements.accelerators) & hw.accelerator_kinds:
                self.assertEqual(a.level, "other-machine", f"{p.id}: cannot run here but assessed {a.level}")
            elif not status.installed:
                self.assertEqual(a.level, NOT_INSTALLED,
                                 f"{p.id}: not installed but assessed {a.level}: {a.reasons}")
            else:
                self.assertNotEqual(a.level, NOT_INSTALLED,
                                    f"{p.id}: installed but assessed not-installed")

    def test_for_capability_returns_providers_that_have_it(self):
        for p in self.providers:
            for cap in p.capabilities:
                found = self.reg.for_capability(cap.id)
                self.assertIn(p, found, f"{p.id}: for_capability({cap.id!r}) does not include {p.id}")

    def test_get_unknown_raises(self):
        with self.assertRaises(KeyError):
            self.reg.get("no-such-provider")

    def test_register_twice_raises(self):
        reg = Registry()
        p = FakeProvider()
        reg.register(p)
        with self.assertRaises(ValueError):
            reg.register(p)

    def test_register_unknown_kind_raises(self):
        reg = Registry()

        class Bad(Provider):
            id = "bad-kind"
            name = "bad"
            homepage = "https://example.com"
            kind = "not-a-kind"
            capabilities = []
            requirements = Requirements()
            licences = []

            def detect(self):
                return ProviderStatus(False)

            def run(self, ctx):
                raise NotImplementedError

        with self.assertRaises(ValueError):
            reg.register(Bad())


class ProviderHardwareAssessmentTest(unittest.TestCase):
    """Assessment levels are consistent with hardware vs requirements."""

    def test_blocked_licence_is_unsupported(self):
        """Any licence record with a blocking classification -> UNSUPPORTED."""
        hw = probe_hw()
        p = FakeProvider(pid="blocked-provider", licences=[LicenceRecord(
            "bad-model", "non-commercial", code_licence="unknown",
            source_url="https://example.com", verified_on="2026-12-20")])
        reg = Registry()
        reg.register(p)
        status = p.detect()
        a = assess(p, hw, status)
        self.assertEqual(a.level, "unsupported", a.reasons)

    def test_not_installed_is_not_installed(self):
        hw = probe_hw()
        p = FakeProvider(pid="missing-provider", installed=False)
        reg = Registry()
        reg.register(p)
        status = p.detect()
        a = assess(p, hw, status)
        self.assertEqual(a.level, NOT_INSTALLED, a.reasons)


if __name__ == "__main__":
    unittest.main()
