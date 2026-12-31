"""The Blender add-on's reading of a game folder."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.blender_addon import apollo_assets


class Models(unittest.TestCase):
    def _version(self, asset: Path, name: str, record_path: str = "model.glb"):
        folder = asset / name
        folder.mkdir(parents=True)
        (folder / "model.glb").write_bytes(b"glTF")
        (folder / "version.json").write_text(json.dumps(
            {"main_artifact": "m:mesh", "artifacts": {"m:mesh": {"kind": "mesh.glb", "path": record_path}}}))

    def test_the_standard_version_wins_over_the_newest(self):
        with tempfile.TemporaryDirectory() as tmp:
            asset = Path(tmp) / "apollo" / "assets" / "crate-1"
            self._version(asset, "v0001")
            self._version(asset, "v0002")
            record = {"name": "Crate", "versions": ["v0001", "v0002"], "approved": None}
            (asset / "asset.json").write_text(json.dumps(record))
            [(_, name, path)] = apollo_assets.models(Path(tmp))
            self.assertEqual((name, path.parent.name), ("Crate", "v0002"))
            (asset / "asset.json").write_text(json.dumps({**record, "approved": "v0001"}))
            self.assertEqual(apollo_assets.model_of(asset).parent.name, "v0001")

    def test_a_record_cannot_name_a_file_outside_its_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            asset = Path(tmp) / "apollo" / "assets" / "bad"
            self._version(asset, "v0001", "../../outside.glb")
            (asset / "apollo").mkdir()
            (asset.parent / "outside.glb").write_bytes(b"glTF")
            (asset / "asset.json").write_text(json.dumps({"versions": ["v0001"]}))
            self.assertEqual(apollo_assets.models(Path(tmp)), [])


if __name__ == "__main__":
    unittest.main()
