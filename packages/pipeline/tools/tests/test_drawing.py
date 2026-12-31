"""Drawings written as SVG: what is refused, and the template run through Godot."""

import tempfile
import unittest
from pathlib import Path

from muse import drawing, workflow_library
from hephaestus import workflow
from hephaestus.assets import Library
from hephaestus.pipeline import run
from hephaestus.providers import default_registry
from apollo_games.providers.godot import godot_exe

SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">'
       '<rect x="24" y="22" width="16" height="38" fill="#7a8ba3" stroke="#22161f" stroke-width="2.2"/></svg>')


def _svg(inside: str) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8">{inside}</svg>'


class ParseTest(unittest.TestCase):
    def test_the_frame_is_the_view_box_or_the_size(self):
        self.assertEqual(drawing.parse(SVG), (64, 64))
        self.assertEqual(drawing.parse('<svg width="32px" height="16"/>'), (32, 16))

    def test_what_is_not_rendered(self):
        for bad in ("not xml", "<p/>", "<svg/>", _svg("<script/>"), _svg('<image href="a.png"/>'),
                    _svg('<use href="other.svg#a"/>'), "<!DOCTYPE svg>" + SVG,
                    _svg("x" * drawing.SVG_LIMIT)):
            with self.subTest(bad[:60]), self.assertRaises(ValueError):
                drawing.parse(bad)


@unittest.skipIf(not godot_exe(), "Godot is not installed")
class TemplateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.library = Library(Path(tmp.name) / "library")
        self.asset = self.library.create("Watch Tower", "sprite")["id"]

    def make(self, svg: str, width: int | None = None) -> dict:
        data = workflow_library.build("sprite-svg")
        if width:
            data["nodes"][1]["params"] = {"width": width}
        pipe = workflow.compile_workflow(data)
        params = workflow.run_params(data, {}, {"svg": svg}, {"name": "Watch Tower"})
        record = self.library.new_version(self.asset, pipe.id, params)
        record["workflow"] = data
        self.library.save_version(record)
        return run(self.library, self.asset, record["version"], pipe, default_registry(), log=lambda m: None)

    def test_svg_becomes_a_packaged_picture(self):
        done = self.make(SVG, width=64)
        self.assertEqual(done["status"], "completed", done["stages"])
        self.assertEqual(done["main_artifact"], "drawing:drawing")
        out = self.library.asset_dir(self.asset) / "exports" / "godot" / done["version"] / "watch-tower"
        self.assertEqual((out / "watch-tower.svg").read_text(encoding="utf-8"), SVG)
        png = (out / "watch-tower.png").read_bytes()
        self.assertEqual(int.from_bytes(png[16:20], "big"), 192)  # 64 at the template's 3x

    def test_the_wrong_frame_or_an_empty_drawing_fails(self):
        for name, args in (("frame", (SVG, 32)), ("empty", (_svg(""),))):
            with self.subTest(name):
                self.assertNotEqual(self.make(*args)["status"], "completed")


if __name__ == "__main__":
    unittest.main()
