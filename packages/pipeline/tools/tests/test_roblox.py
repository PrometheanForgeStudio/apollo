import json
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from apollo_games import roblox
from muse.lib.ai_defaults import mlx_venv_python


def _has_worker_packages() -> bool:
    try:
        return subprocess.run([mlx_venv_python(), "-c", "import numpy, PIL"], capture_output=True,
                              timeout=60).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _glb(height: float, node: dict | None = None) -> bytes:
    """One triangle, `height` metres tall, placed by one node."""
    binary = struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, height, 0)
    document = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": len(binary)}],
                "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(binary)}],
                "accessors": [{"bufferView": 0, "count": 3, "componentType": 5126, "type": "VEC3",
                               "min": [0, 0, 0], "max": [1, height, 0]}],
                "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
                "nodes": [{"mesh": 0, **(node or {})}], "scenes": [{"nodes": [0]}]}
    text = json.dumps(document).encode()
    text += b" " * (-len(text) % 4)
    chunks = struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(binary), 0x004E4942) + binary
    return struct.pack("<III", 0x46546C67, 2, 12 + len(chunks)) + chunks


def _package(root: Path, files: dict[str, str], **glb) -> Path:
    pkg = root / "crate"
    pkg.mkdir(parents=True)
    for name in files.values():
        (pkg / name).write_bytes(_glb(**{"height": 1.4, **glb}))
    (pkg / "LICENSES.md").write_text("# Licences\n")
    (pkg / "crate.asset-manifest.json").write_text(json.dumps({"files": files}))
    return pkg


class RobloxTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_an_existing_folder_is_never_replaced(self):
        dest = self.root / "out"
        dest.mkdir()
        (dest / "mine.txt").write_text("keep")
        with self.assertRaisesRegex(roblox.RobloxError, "not overwritten"):
            roblox.export_package(_package(self.root, {"mesh": "crate.glb"}), dest)
        self.assertEqual([p.name for p in dest.iterdir()], ["mine.txt"])

    def test_a_folder_that_is_not_a_package_is_refused(self):
        with self.assertRaisesRegex(roblox.RobloxError, "manifest"):
            roblox.export_package(self.root, self.root / "out")

    @unittest.skipUnless(_has_worker_packages(), "the AI venv with numpy and Pillow is not installed")
    def test_a_package_comes_out_in_studs_with_its_licences(self):
        report = roblox.export_package(_package(self.root, {"mesh": "crate.glb", "lod1": "crate_LOD1.glb"}),
                                       self.root / "out")
        self.assertTrue(report["passed"])
        self.assertEqual([m["size_studs"] for m in report["models"]], [[3.57, 5.0, 0.0]])
        self.assertEqual(sorted(p.name for p in (self.root / "out").iterdir()),
                         ["HOW-TO-IMPORT.txt", "LICENSES.md", "check.json", "model.glb"])

    @unittest.skipUnless(_has_worker_packages(), "the AI venv with numpy and Pillow is not installed")
    def test_a_node_transform_counts_towards_the_size(self):
        pkg = _package(self.root, {"mesh": "crate.glb"}, node={"scale": [2, 2, 2]})
        report = roblox.export_package(pkg, self.root / "out", height_studs=10)
        self.assertEqual(report["models"][0]["size_studs"], [7.14, 10.0, 0.0])

    @unittest.skipUnless(_has_worker_packages(), "the AI venv with numpy and Pillow is not installed")
    def test_a_sheet_gets_a_folder_per_prop(self):
        files = {"prop_01": "a.glb", "prop_01_lod1": "a1.glb", "prop_02": "b.glb"}
        report = roblox.export_package(_package(self.root, files), self.root / "out")
        self.assertEqual([m["name"] for m in report["models"]], ["prop_01", "prop_02"])
        self.assertTrue((self.root / "out" / "prop_02" / "model.glb").exists())

    @unittest.skipUnless(_has_worker_packages(), "the AI venv with numpy and Pillow is not installed")
    def test_a_failure_says_why_and_leaves_nothing(self):
        pkg = _package(self.root, {"mesh": "crate.glb"})
        with self.assertRaisesRegex(roblox.RobloxError, "height_studs must be"):
            roblox.export_package(pkg, self.root / "out", height_studs=9999)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["crate"])


if __name__ == "__main__":
    unittest.main()
