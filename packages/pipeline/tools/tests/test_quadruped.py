import json
import math
import struct
import tempfile
import unittest
from pathlib import Path

from tools.core import glb, pipelines


def _glb(points) -> bytes:
    binary = b"".join(struct.pack("<3f", *p) for p in points)
    document = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": len(binary)}],
                "bufferViews": [{"buffer": 0, "byteLength": len(binary)}],
                "accessors": [{"bufferView": 0, "count": len(points), "componentType": 5126, "type": "VEC3",
                               "min": [min(p[k] for p in points) for k in range(3)],
                               "max": [max(p[k] for p in points) for k in range(3)]}],
                "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
                "nodes": [{"mesh": 0}], "scenes": [{"nodes": [0]}], "scene": 0}
    text = json.dumps(document).encode()
    text += b" " * (-len(text) % 4)
    chunks = struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(binary), 0x004E4942) + binary
    return struct.pack("<III", 0x46546C67, 2, 12 + len(chunks)) + chunks


def _build(**params):
    params = {"path": "dog.glb", "body": "quadruped", **params}
    return {s.id: s for s in pipelines.get("character-3d").build(params)}


class QuadrupedTests(unittest.TestCase):
    def test_an_animal_gets_the_learned_rig_and_its_own_gaits(self):
        stages = _build(motions="idle,walk")
        self.assertEqual(stages["rig"].provider, "skintokens")
        self.assertEqual(stages["rig"].params["body"], "quadruped")
        self.assertEqual(stages["animate"].provider, "kiln-quadruped")
        self.assertEqual(stages["face-front"].params, {"degrees": 0, "square": True})

    def test_a_humanoid_is_as_before(self):
        stages = _build(body="humanoid", **{"provider.rig": "skintokens"}, motions="idle,run")
        self.assertNotIn("body", stages["rig"].params)
        self.assertEqual(stages["animate"].provider, "kiln-motions")

    def test_what_an_animal_cannot_have_is_refused(self):
        for params, why in (({"motions": "dance"}, "idle and walk"), ({"provider.rig": "blender-rigify"}, "SkinTokens"),
                            ({"bone_names": "unity"}, "humanoids"), ({"body": "bird"}, "body must be"),
                            ({"facing": "up"}, "facing must be")):
            with self.subTest(params), self.assertRaisesRegex(ValueError, why):
                _build(**params)

    def test_a_side_on_animal_is_turned_to_face_forward(self):
        stages = _build(facing="left")
        self.assertEqual(stages["face-front"].params["degrees"], 90)
        self.assertEqual(stages["process"].inputs["mesh"], "face-front:mesh")

    def test_turning_moves_the_left_of_the_picture_to_the_front(self):
        """A point at -X (a head pointing to the picture's left) must end up at +Z."""
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp) / "a.glb", Path(tmp) / "b.glb"
            source.write_bytes(_glb([(-2, 0, 0), (0, 0, 0), (0, 1, 0)]))
            glb.turn(source, target, 90)
            turned = glb.read(target)
        self.assertAlmostEqual(turned.size[2], 2, places=5)
        self.assertAlmostEqual(turned.bounds_min[2], 0, places=5)

    def test_a_crooked_animal_is_squared_up(self):
        """A lopsided-free shape turned 13 degrees: the fix turns it back."""
        points = []
        for i in range(21):
            for j in range(61):
                x, z = -0.2 + i * 0.02, -0.6 + j * 0.02
                width = 0.2 if z < 0.2 else 0.08          # a narrower head end, so there is one mirror plane
                if abs(x) <= width:
                    points += [(x, 0.0, z), (x, 0.1, z)]
        c, s = math.cos(math.radians(13)), math.sin(math.radians(13))
        turned = [(x * c + z * s, y, z * c - x * s) for x, y, z in points]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.glb"
            path.write_bytes(_glb(turned))
            self.assertAlmostEqual(glb.symmetry_yaw(path), -13, delta=2)
            path.write_bytes(_glb(points))
            self.assertEqual(glb.symmetry_yaw(path), 0)


if __name__ == "__main__":
    unittest.main()
