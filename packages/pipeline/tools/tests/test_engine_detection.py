"""Which engine a game folder is for."""

import json
import tempfile
import unittest
from pathlib import Path

from tools.core import engines

MARKERS = {
    "bevy": ("Cargo.toml", '[dependencies]\nbevy = "0.16"\n'),
    "ebitengine": ("go.mod", "require github.com/hajimehoshi/ebiten/v2 v2.8.0\n"),
    "pygame": ("requirements.txt", "pygame-ce\n"),
    "love": ("main.lua", ""),
    "defold": ("game.project", ""),
    "roblox": ("default.project.json", "{}"),
    "threejs": ("package.json", json.dumps({"dependencies": {"phaser": "3.90.0"}})),
}


class DetectTest(unittest.TestCase):
    def test_each_engine_by_its_own_file(self) -> None:
        for engine, (name, text) in MARKERS.items():
            with self.subTest(engine), tempfile.TemporaryDirectory() as folder:
                (Path(folder) / name).write_text(text, "utf-8")
                self.assertEqual(engines.detect(Path(folder))["id"], engine)

    def test_a_folder_without_one_has_no_engine(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "Cargo.toml").write_text('[package]\nname = "tool"\n', "utf-8")
            self.assertIsNone(engines.detect(Path(folder)))
