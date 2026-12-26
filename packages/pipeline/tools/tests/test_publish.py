import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.core.publish import PublishError, check_assets_dir, default_assets_dir, publish, published


class PublishTest(unittest.TestCase):
    def setUp(self):
        self.game = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.game)
        home = self.game / "apollo"
        (home / "assets").mkdir(parents=True)
        (home / "project.json").write_text(json.dumps({"schema": "apollo.project/1"}))
        self.library = home / "assets"
        self.asset = {"id": "barrel-abc123", "name": "Barrel", "engine": "godot", "category": "prop"}

    def package(self, version, files, asset=None):
        asset = asset or self.asset
        folder = self.library / asset["id"] / "exports" / "godot" / version / "barrel"
        folder.mkdir(parents=True)
        for name, text in files.items():
            (folder / name).write_text(text)

    def test_a_new_version_replaces_the_one_in_the_game(self):
        self.package("v0001", {"barrel.glb": "one", "barrel_LOD1.glb": "lod"})
        self.package("v0002", {"barrel.glb": "two"})
        self.assertIsNone(published(self.library, self.asset["id"]))
        publish(self.library, self.asset, "v0001")
        publish(self.library, self.asset, "v0002")
        out = self.game / "assets" / "props" / "barrel"
        self.assertEqual((out / "barrel.glb").read_text(), "two")
        self.assertFalse((out / "barrel_LOD1.glb").exists())
        self.assertEqual(published(self.library, self.asset["id"])["version"], "v0002")
        publish(self.library, self.asset, "v0001")
        self.assertEqual((out / "barrel.glb").read_text(), "one")

    def test_a_file_changed_in_the_game_stops_the_copy(self):
        self.package("v0001", {"barrel.glb": "one", "notes.md": "a"})
        self.package("v0002", {"barrel.glb": "two", "notes.md": "b"})
        publish(self.library, self.asset, "v0001")
        out = self.game / "assets" / "props" / "barrel"
        (out / "notes.md").write_text("mine")
        with self.assertRaises(PublishError):
            publish(self.library, self.asset, "v0002")
        self.assertEqual((out / "barrel.glb").read_text(), "one")
        self.assertEqual((out / "notes.md").read_text(), "mine")

    def test_the_games_own_folder_of_that_name_is_left_alone(self):
        own = self.game / "assets" / "props" / "barrel"
        own.mkdir(parents=True)
        (own / "barrel.glb").write_text("hand made")
        self.package("v0001", {"barrel.glb": "one"})
        publish(self.library, self.asset, "v0001")
        self.assertEqual((own / "barrel.glb").read_text(), "hand made")
        self.assertEqual((self.game / "assets" / "props" / self.asset["id"] / "barrel.glb").read_text(), "one")

    def test_reports_stay_behind_and_a_new_folder_moves_the_asset(self):
        self.package("v0001", {"barrel.glb": "one", "LICENSES.md": "l", "validation.json": "{}",
                               "barrel.asset-manifest.json": "{}"})
        publish(self.library, self.asset, "v0001")
        old = self.game / "assets" / "props" / "barrel"
        self.assertEqual(sorted(p.name for p in old.iterdir()), ["LICENSES.md", "barrel.glb"])
        marker = self.game / "apollo" / "project.json"
        marker.write_text(json.dumps({"schema": "apollo.project/1", "assets_dir": "art"}))
        publish(self.library, self.asset, "v0001")
        self.assertTrue((self.game / "art" / "props" / "barrel" / "barrel.glb").is_file())
        self.assertFalse((self.game / "assets").exists())

    def test_only_a_project_folder_gets_copies(self):
        (self.game / "apollo" / "project.json").unlink()
        self.package("v0001", {"barrel.glb": "one"})
        self.assertIsNone(publish(self.library, self.asset, "v0001"))
        self.assertFalse((self.game / "assets").exists())

    def test_where_assets_go(self):
        self.assertEqual(default_assets_dir(self.game), "assets")
        (self.game / "Assets").mkdir()
        (self.game / "ProjectSettings").mkdir()
        self.assertEqual(default_assets_dir(self.game), "Assets/Apollo")
        self.assertEqual(check_assets_dir(self.game, "art/props"), "art/props")
        for bad in ("", ".", "..", "../out", "/tmp", "apollo/assets"):
            with self.assertRaises(PublishError, msg=bad):
                check_assets_dir(self.game, bad)


if __name__ == "__main__":
    unittest.main()
