"""Direct3D-V3 without the model: what the run is given, its approval, and the machine checks."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from muse.models.direct3d import install as setup
from muse import workflow_library
from hephaestus import gpu, optin

from hephaestus.components import installer as components
from hephaestus.providers import NOT_INSTALLED, ProviderStatus, assess
from muse.models.direct3d.provider import Direct3DV3
from muse.models.direct3d.inputs_provider import Direct3DNormals, VecShape
from muse.workflow.catalog import NODE_TYPES


class Direct3DTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = mock.patch.dict(os.environ, {"APOLLO_OPTINS": str(self.root / "opt-ins.json"),
                                           "APOLLO_DIRECT3D_DIR": str(self.root / "engine")})
        env.start()
        self.addCleanup(env.stop)
        # A 1x1 RGBA PNG header is all has_alpha reads.
        self.picture = self.root / "cut.png"
        self.picture.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(4) + b"IHDR" + bytes(9) + b"\x06" + bytes(8))

    def context(self, **params):
        ctx = mock.Mock(inputs={"image": str(self.picture), "mesh": str(self.root / "coarse.glb")},
                        params=params, work_dir=self.root, timeout_s=None)
        return ctx

    def run_provider(self, **params):
        """No model here: the process is stood in for, to check what it is given."""
        calls = []

        def fake(argv, *a, **k):
            calls.append([str(x) for x in argv])
            (self.root / "direct3d.glb").write_bytes(b"glTF")

        with mock.patch.object(setup, "missing", return_value=[]), \
                mock.patch("hephaestus.procs.run", side_effect=fake):
            return Direct3DV3().run(self.context(**params)), calls[0]

    def test_geometry_needs_no_approval_and_loads_no_painter(self):
        out, argv = self.run_provider(resolution="512", seed=7)
        self.assertNotIn("--texture", argv)
        self.assertEqual(argv[argv.index("--resolution") + 1], "512")
        self.assertEqual(out.licences, [])

    def test_painting_needs_approval_and_is_marked(self):
        with self.assertRaisesRegex(RuntimeError, "approve"):
            self.run_provider(texture=True)
        optin.accept("direct3d-texture", "US")
        setup.extra_marker("texture").parent.mkdir(parents=True)
        setup.extra_marker("texture").write_text("x", encoding="utf-8")
        out, argv = self.run_provider(texture=True)
        self.assertIn("--texture", argv)
        self.assertEqual([r.classification for r in out.licences], ["non-commercial"])

    def test_the_painter_is_not_installed_without_approval(self):
        with self.assertRaisesRegex(RuntimeError, "approve"):
            setup.setup(("texture",))
        self.assertFalse(components.get("direct3d-texture").installable)

    def test_the_provider_is_not_off_for_the_painters_licence(self):
        with mock.patch("hephaestus.hardware.Hardware") as hardware:
            hardware.os, hardware.accelerator_kinds, hardware.memory_gb = "linux", {"cuda"}, 64.0
            self.assertEqual(assess(Direct3DV3(), hardware, ProviderStatus(False)).level, NOT_INSTALLED)

    def test_what_the_machine_lacks_is_said(self):
        for kwargs, words in (({"driver": (12, 8)}, "driver"), ({"nvcc": (12, 8)}, "nvcc"),
                              ({"capability": "75"}, "RTX 30")):
            with self.subTest(words), machine(**kwargs), self.assertRaisesRegex(RuntimeError, words):
                setup.check_machine()
        with mock.patch.object(gpu, "linux_vendor", return_value="amd"), self.assertRaises(RuntimeError):
            setup.check_machine()

    def test_the_coarse_mesh_and_normal_map_are_off_until_approved(self):
        for provider, extra in ((VecShape(), "vecshape"), (Direct3DNormals(), "qwen")):
            with self.subTest(extra):
                with self.assertRaisesRegex(RuntimeError, "agree"):
                    provider.run(self.context())
                with self.assertRaisesRegex(RuntimeError, "approve"):
                    setup.setup((extra,))
                self.assertFalse(components.get(setup.approval(extra)).installable)

    def test_approving_one_turns_on_no_other(self):
        optin.accept("direct3d-qwen", "US")
        self.assertIsNone(optin.accepted("direct3d-vecshape"))
        self.assertIn("territory-restricted", [r.classification for r in VecShape.licences])
        self.assertIn("non-commercial", [r.classification for r in Direct3DNormals.licences])

    def test_each_gets_its_own_copy_of_the_models(self):
        """No model here: the processes are stood in for, to check what they are given."""
        for provider, out, script in ((VecShape(), "coarse.glb", "coarse.py"),
                                      (Direct3DNormals(), "normal.png", "normal_map.py")):
            optin.accept(provider.opt_in, "US")
            calls = []

            def fake(argv, *a, **k):
                calls.append([str(x) for x in argv])
                (self.root / out).write_bytes(b"x")

            with self.subTest(script), mock.patch.object(setup, "missing", return_value=[]), \
                    mock.patch.object(Path, "is_file", return_value=True), \
                    mock.patch.object(optin, "accepted", return_value={"country": "US"}), \
                    mock.patch("muse.models.direct3d.inputs_provider.has_alpha", return_value=True), \
                    mock.patch("hephaestus.procs.run", side_effect=fake):
                provider.run(self.context(seed=5))
            self.assertTrue(calls[0][1].endswith(script))
            self.assertIn(str(setup.engine_dir() / "models" / ("vecshape" if out == "coarse.glb" else "qwen")),
                          calls[0])

    def test_the_template_is_upstreams_pipeline(self):
        graph = workflow_library.build("direct3d-model")
        self.assertLessEqual({"mesh.coarse", "image.draw-normal-map", "mesh.refine"},
                             {n["type"] for n in graph["nodes"]})

    def test_the_node_is_listed(self):
        node = NODE_TYPES["mesh.refine"]
        self.assertEqual((node.provider, node.takes("mesh")), ("direct3d", "mesh"))


def machine(capability="89", driver=(13, 0), nvcc=(13, 0)):
    return mock.patch.multiple(gpu, linux_vendor=lambda: "nvidia", compute_capability=lambda: capability,
                               driver_cuda=lambda: driver, nvcc_version=lambda: nvcc)


if __name__ == "__main__":
    unittest.main()
