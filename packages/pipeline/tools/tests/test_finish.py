"""How a mesh is finished: what is reduced by, the lower levels, and the web copies."""

from __future__ import annotations

import unittest

from tools.core import pipelines


def _plan(pipeline: str, **params) -> dict:
    return {s.id: s for s in pipelines.PIPELINES[pipeline].build({"recipe": "crate", "path": "x.glb", **params})}


class FinishPlanTest(unittest.TestCase):
    def test_defaults_add_no_web_copy_and_bake_the_levels(self):
        plan = _plan("prop-3d", lods="2")
        self.assertNotIn("web", plan)
        self.assertEqual(plan["process"].params["cleanup"], "auto")
        self.assertTrue(plan["lods"].params["bake"])

    def test_web_copy_covers_the_model_and_every_level(self):
        plan = _plan("prop-3d", lods="2", web_copy="yes", cleanup="quads", lod_bake="no")
        self.assertEqual(plan["web"].inputs, {"mesh": "process:mesh", "lod1": "lods:lod1", "lod2": "lods:lod2"})
        self.assertEqual(plan["process"].params["cleanup"], "quads")
        self.assertFalse(plan["lods"].params["bake"])

    def test_a_character_gets_the_copy_of_its_rigged_mesh(self):
        plan = _plan("character-3d", web_copy="yes", provider_rig="blender-rigify")
        self.assertEqual(plan["web"].inputs, {"mesh": "rig:mesh"})

    def test_unknown_choices_are_refused(self):
        for params in ({"cleanup": "melt"}, {"web_copy": "maybe"}, {"lods": "1", "lod_bake": "?"}):
            with self.subTest(params), self.assertRaises(ValueError):
                _plan("prop-3d", **params)


if __name__ == "__main__":
    unittest.main()
