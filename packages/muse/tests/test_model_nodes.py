"""The nodes that run a downloaded model: what can be checked without one."""

import unittest
from importlib.util import find_spec

from muse.models.acestep import install as acestep_setup
from hephaestus import workflow
from muse.models.kimodo.provider import mixamo_names
from hephaestus.providers.registry import default_registry

NODES = ["audio.speak", "audio.clone", "audio.transcribe", "audio.separate", "audio.change-voice", "audio.repaint",
         "image.depth", "image.pose", "image.estimate-material", "image.layers", "image.camera-views",
         "rig.motion-from-video", "rig.motion-from-text", "mesh.split-parts"]


class ModelNodeTest(unittest.TestCase):
    def test_each_node_has_a_provider_of_its_capability_with_its_ports(self):
        registry = default_registry()
        for name in NODES:
            kind = workflow.NODE_TYPES[name]
            capability = next(c for c in registry.get(kind.provider).capabilities if c.id == kind.capability)
            self.assertLessEqual(set(kind.outputs), set(capability.outputs), name)

    def test_motion_joints_get_mixamo_names_all_at_once(self):
        bvh = "ROOT Hips\n  JOINT LeftLeg\n    JOINT LeftShin\n      JOINT Chest\nMOTION\n"
        self.assertEqual(mixamo_names(bvh),
                         "ROOT Hips\n  JOINT LeftUpLeg\n    JOINT LeftLeg\n      JOINT Spine02\nMOTION\n")

    @unittest.skipUnless(find_spec("numpy") and find_spec("torch") and find_spec("transformers"),
                         "the parts script runs in the AI environment")
    def test_patches_marked_together_are_one_part(self):
        import numpy as np

        from muse.ai_scripts.parts.run import parts

        # Six patches in a row. Two views mark the first three as one region and the next two as
        # another; no view shows the last one, so it goes with its neighbour.
        views = [{0: 1, 1: 1, 2: 1, 3: 2, 4: 2}, {0: 5, 1: 5, 2: 5, 3: 9, 4: 9}]
        touching = np.array([[i, i + 1] for i in range(5)])
        made = parts(views, touching, np.ones(6), 8).tolist()
        self.assertEqual(len({*made[:3]}), 1)
        self.assertEqual(len({*made[3:]}), 1)
        self.assertNotEqual(made[0], made[3])

    def test_repainting_asks_for_no_song_planner(self):
        full, without = acestep_setup.missing(), acestep_setup.missing(planner=False)
        self.assertNotIn(acestep_setup.PLANNER, " ".join(without))
        self.assertLessEqual(len(without), len(full))


if __name__ == "__main__":
    unittest.main()
