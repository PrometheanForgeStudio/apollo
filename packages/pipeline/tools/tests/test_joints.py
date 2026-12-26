"""Moving a joint of a rigged GLB: the joint goes, everything else stays."""

from __future__ import annotations

import json
import math
import struct
import tempfile
import unittest
from pathlib import Path

from tools.core import glb, joints, pipelines

HALF = math.sqrt(0.5)


def _inverse_bind(world: list[float]) -> list[float]:
    """The inverse of a rotation-and-translation matrix (column-major)."""
    r = [world[0], world[4], world[8], 0, world[1], world[5], world[9], 0, world[2], world[6], world[10], 0]
    t = [-sum(world[c * 4 + k] * world[12 + k] for k in range(3)) for c in range(3)]
    return [*r, *t, 1]


def _rig(path: Path) -> None:
    """Three joints in a chain under a turned root, so local and world axes differ."""
    nodes = [{"name": "hips", "translation": [0, 1, 0], "rotation": [0, 0, HALF, HALF], "children": [1]},
             {"name": "spine", "translation": [0.5, 0, 0], "children": [2]},
             {"name": "head", "translation": [0.25, 0, 0]}]
    worlds = joints._worlds(nodes)
    data = b"".join(struct.pack("<16f", *_inverse_bind(worlds[i])) for i in range(3))
    doc = {"asset": {"version": "2.0"}, "nodes": nodes, "scenes": [{"nodes": [0]}],
           "skins": [{"joints": [0, 1, 2], "inverseBindMatrices": 0}],
           "buffers": [{"byteLength": len(data)}], "bufferViews": [{"buffer": 0, "byteLength": len(data)}],
           "accessors": [{"bufferView": 0, "componentType": 5126, "type": "MAT4", "count": 3}]}
    body = json.dumps(doc).encode()
    body += b" " * (-len(body) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(body) + len(data))
                     + struct.pack("<I4s", len(body), b"JSON") + body
                     + struct.pack("<I4s", len(data), b"BIN\0") + data)


def _rest(path: Path) -> list[list[float]]:
    """jointWorld x inverseBind for each joint: the identity while the rest pose is untouched."""
    doc, binary = glb._load(path)
    worlds = joints._worlds(doc["nodes"])
    return [glb._mat_mul(worlds[i], list(struct.unpack_from("<16f", binary, 64 * i))) for i in range(3)]


class MoveJointTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source, self.target = Path(folder.name) / "rig.glb", Path(folder.name) / "moved.glb"
        _rig(self.source)

    def test_only_the_named_joint_moves_and_the_rest_pose_is_unchanged(self):
        before = joints.positions(self.source)
        joints.move(self.source, self.target, {"spine": (0.1, -0.2, 0.05)})
        after = joints.positions(self.target)
        for axis, delta in enumerate((0.1, -0.2, 0.05)):
            self.assertAlmostEqual(after["spine"][axis], before["spine"][axis] + delta, places=5)
            for other in ("hips", "head"):
                self.assertAlmostEqual(after[other][axis], before[other][axis], places=5)
        identity = [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0]
        for matrix in _rest(self.target):
            for got, want in zip(matrix, identity):
                self.assertAlmostEqual(got, want, places=5)

    def test_unknown_joints_and_bad_lists_are_refused(self):
        with self.assertRaisesRegex(glb.GlbError, "no joint named tail"):
            joints.move(self.source, self.target, {"tail": (0, 0, 0)})
        for text in ("", "spine", "spine=1,2", "spine=0,0,nan", "spine=0,0,9"):
            with self.subTest(text), self.assertRaises(ValueError):
                joints.parse(text)

    def test_the_plan_moves_the_rig_then_plays_the_motions_again(self):
        plan = pipelines.PIPELINES["character-3d"].build({
            "joint_version": "v0001", "joints": "spine=0,0.02,0", "provider.rig": "skintokens",
            "motions": "walk", "hero_face": "yes", "source": "image"})
        ids = [s.id for s in plan]
        self.assertEqual(ids[:3], ["base", "rig", "animate"])
        self.assertNotIn("source", ids)


if __name__ == "__main__":
    unittest.main()
