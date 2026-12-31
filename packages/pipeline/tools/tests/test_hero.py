import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.core import pipelines

from tools.core.components import installer as components
from tools.core import realesrgan_setup as esrgan


def _build(**params):
    params = {"source": "image", "image": "a.png", "hero_face": "yes", **params}
    return {s.id: s for s in pipelines.get("character-3d").build(params)}


class HeroTests(unittest.TestCase):
    def test_the_head_is_built_alone_and_grafted_before_the_rig(self):
        stages = _build(max_triangles=30000)
        order = list(stages)
        self.assertLess(order.index("body-rig"), order.index("head-crop"))
        self.assertLess(order.index("graft"), order.index("process"))
        self.assertEqual(stages["head-source"].inputs["image"], "head-cutout:image")
        self.assertEqual(stages["process"].inputs["mesh"], "graft:mesh")
        self.assertTrue(stages["process"].params["join"])
        # The two parts share the budget, so joining them needs no further reduction.
        self.assertEqual(stages["body-process"].params["max_triangles"]
                         + stages["head-process"].params["max_triangles"], 30000)

    def test_without_it_nothing_changes(self):
        stages = _build(hero_face="no")
        self.assertNotIn("graft", stages)
        self.assertFalse(stages["process"].params["join"])

    def test_it_needs_a_humanoid_from_a_picture_made_with_pixal3d(self):
        for params, why in (({"source": "import", "path": "a.glb"}, "from a picture"),
                            ({"body": "quadruped"}, "humanoid"),
                            ({"provider.source": "trellis-cpp"}, "Pixal3D"), ({"hero_face": "maybe"}, "yes or no")):
            with self.subTest(params), self.assertRaisesRegex(ValueError, why):
                _build(**params)

    def test_removing_the_upscaler_takes_only_its_own_file(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"APOLLO_REALESRGAN_DIR": tmp}):
            esrgan.weights().write_bytes(b"x")
            (Path(tmp) / "mine.pth").write_bytes(b"keep")
            self.assertFalse(components.get("realesrgan").installed)     # wrong size: not the real file
            components.remove("realesrgan")
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["mine.pth"])

    def test_what_it_needs_is_on_the_downloads_page(self):
        self.assertIn("trimesh", components.PYTHON.values())
        self.assertIn("rtree", components.PYTHON.values())
        self.assertIn("realesrgan", [c.id for c in components.catalog()])



class NeckCutTest(unittest.TestCase):
    def stages(self, **params):
        base = {"source": "image", "image": "a.png", "provider.rig": "skintokens"}
        return {s.id: s for s in pipelines.get("character-3d").build({**base, **params})}

    def test_the_cut_reaches_the_graft(self):
        self.assertEqual(self.stages(hero_face="yes", neck_cut="82.5")["graft"].params, {"neck_cut": 82.5})
        self.assertEqual(self.stages(hero_face="yes")["graft"].params, {})

    def test_grafting_again_builds_nothing_again(self):
        plan = self.stages(graft_version="v0001", neck_cut=80)
        self.assertEqual(list(plan)[:2], ["base", "graft"])
        for built in ("source", "head-source", "body-rig", "head-crop"):
            self.assertNotIn(built, plan)
        self.assertIn("rig", plan)

    def test_a_cut_outside_the_model_or_without_a_hero_face_is_refused(self):
        with self.assertRaisesRegex(ValueError, "between 0 and 100"):
            self.stages(hero_face="yes", neck_cut=120)
        with self.assertRaisesRegex(ValueError, "for a hero face"):
            self.stages(neck_cut=80)


if __name__ == "__main__":
    unittest.main()
