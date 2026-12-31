"""Joint positions become a motion: a T-pose turns nothing, a lowered arm turns its bone."""

import unittest

from tools.core import motion_bvh


def t_pose() -> dict:
    points = {"hip": (0.1, -0.05), "knee": (0.1, -0.47), "ankle": (0.1, -0.89), "foot_index": (0.1, -0.95),
              "shoulder": (0.17, 0.46), "elbow": (0.45, 0.46), "wrist": (0.71, 0.46), "index": (0.8, 0.46),
              "ear": (0.08, 0.72)}
    seen = {}
    for side, sign in (("left_", 1), ("right_", -1)):
        for name, (x, y) in points.items():
            seen[side + name] = (sign * x, y, 0.14 if name == "foot_index" else 0.0)
    return seen


class MotionTest(unittest.TestCase):
    def test_a_t_pose_turns_nothing(self):
        for name, turn in motion_bvh.rotations(t_pose()).items():
            for r in range(3):
                for c in range(3):
                    self.assertAlmostEqual(turn[r][c], float(r == c), places=2, msg=name)

    def test_a_lowered_arm_points_down(self):
        seen = t_pose()
        seen["left_elbow"], seen["left_wrist"], seen["left_index"] = (0.17, 0.18, 0), (0.17, -0.08, 0), (0.17, -0.2, 0)
        turn = motion_bvh.rotations(seen)["LeftArm"]
        self.assertAlmostEqual(turn[1][0], -1.0, places=2)  # what pointed to the left now points down

    def test_the_file_has_a_row_for_each_frame(self):
        text = motion_bvh.bvh([t_pose(), t_pose()], 30)
        rows = text.split("Frame Time:")[1].strip().splitlines()[1:]
        self.assertEqual(len(rows), 2)
        self.assertEqual(len(rows[0].split()), 3 + 3 * len(motion_bvh.SKELETON))
        with self.assertRaisesRegex(ValueError, "no person"):
            motion_bvh.bvh([], 30)
