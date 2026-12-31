"""Joint positions seen in a video, as a motion: a BVH skeleton that `rig.apply-motion` can play.

Positions are metres with Y up and the person facing +Z, centred on the hips, as
`ai_scripts/vision/run.py` gives them. Only rotations are recovered: the hips stay where they are
and rise or fall so that the lower foot stays on the ground. Pure Python.
"""

from __future__ import annotations

import math

# BVH bone -> (parent, offset from the parent at rest, in metres). A T-pose, left toward +X.
SKELETON = {
    "Hips": (None, (0.0, 0.0, 0.0)),
    "Spine": ("Hips", (0.0, 0.10, 0.0)),
    "Spine1": ("Spine", (0.0, 0.13, 0.0)),
    "Spine2": ("Spine1", (0.0, 0.13, 0.0)),
    "Neck": ("Spine2", (0.0, 0.14, 0.0)),
    "Head": ("Neck", (0.0, 0.10, 0.0)),
    **{side + name: (parent if parent == "Spine2" or parent == "Hips" else side + parent,
                     (sign * x, y, z))
       for side, sign in (("Left", 1), ("Right", -1))
       for name, parent, (x, y, z) in (
           ("Shoulder", "Spine2", (0.05, 0.10, 0.0)), ("Arm", "Shoulder", (0.12, 0.0, 0.0)),
           ("ForeArm", "Arm", (0.28, 0.0, 0.0)), ("Hand", "ForeArm", (0.26, 0.0, 0.0)),
           ("UpLeg", "Hips", (0.10, -0.05, 0.0)), ("Leg", "UpLeg", (0.0, -0.42, 0.0)),
           ("Foot", "Leg", (0.0, -0.42, 0.0)), ("ToeBase", "Foot", (0.0, -0.06, 0.14)))},
}
# Which way each bone points, from what is seen: bone -> (from point, to point).
AIMS = {side + bone: (side.lower() + a, side.lower() + b) for side in ("Left", "Right") for bone, a, b in (
    ("Arm", "_shoulder", "_elbow"), ("ForeArm", "_elbow", "_wrist"), ("Hand", "_wrist", "_index"),
    ("UpLeg", "_hip", "_knee"), ("Leg", "_knee", "_ankle"), ("Foot", "_ankle", "_foot_index"))}
# The bone that continues each one: its rest offset is which way the bone points at rest. A hand has
# none, and points sideways.
NEXT = {"Arm": "ForeArm", "ForeArm": "Hand", "UpLeg": "Leg", "Leg": "Foot", "Foot": "ToeBase"}


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _mid(a, b):
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2)


def _unit(v):
    length = math.sqrt(sum(x * x for x in v))
    return (v[0] / length, v[1] / length, v[2] / length) if length > 1e-9 else (0.0, 1.0, 0.0)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _mul(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(3)) for c in range(3)] for r in range(3)]


def _turn(m, v):
    return tuple(_dot(row, v) for row in m)


def _transpose(m):
    return [list(row) for row in zip(*m)]


IDENTITY = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]


def _arc(a, b):
    """The shortest rotation that takes direction `a` onto `b`."""
    a, b = _unit(a), _unit(b)
    axis, c = _cross(a, b), _dot(a, b)
    if c < -0.9999:  # opposite: half a turn about anything square to them
        x = _unit(_cross(a, (1, 0, 0) if abs(a[0]) < 0.9 else (0, 1, 0)))
        return [[2 * x[r] * x[c2] - (r == c2) for c2 in range(3)] for r in range(3)]
    k = 1 / (1 + c)
    x, y, z = axis
    return [[c + k * x * x, k * x * y - z, k * x * z + y],
            [k * x * y + z, c + k * y * y, k * y * z - x],
            [k * x * z - y, k * y * z + x, c + k * z * z]]


def _frame(left, up):
    """The rotation of a body part whose left is `left` and whose up is near `up`."""
    x = _unit(left)
    z = _unit(_cross(x, up))
    return _transpose([x, _cross(z, x), z])


def _zxy(m):
    """Degrees of Z, X, Y for m = Rz · Rx · Ry, the order the file's channels say."""
    x = math.asin(max(-1.0, min(1.0, m[2][1])))
    if abs(m[2][1]) < 0.9999:
        z, y = math.atan2(-m[0][1], m[1][1]), math.atan2(-m[2][0], m[2][2])
    else:
        z, y = math.atan2(m[1][0], m[0][0]), 0.0
    return tuple(math.degrees(v) for v in (z, x, y))


def rotations(seen: dict) -> dict:
    """Each bone's rotation from rest, in the world, for one frame of named points."""
    hips = _mid(seen["left_hip"], seen["right_hip"])
    chest = _mid(seen["left_shoulder"], seen["right_shoulder"])
    spine = _sub(chest, hips)
    pelvis = _frame(_sub(seen["left_hip"], seen["right_hip"]), spine)
    torso = _frame(_sub(seen["left_shoulder"], seen["right_shoulder"]), spine)
    found = {"Hips": pelvis, "Spine": pelvis, "Spine1": torso, "Spine2": torso}
    for bone, (parent, _) in SKELETON.items():
        if bone in found:
            continue
        carried = found[parent]
        if bone == "Head":
            # Turned and tilted by the line of the ears. How far it nods is not taken: the depth of
            # the face is too unsure.
            ears = _sub(seen["left_ear"], seen["right_ear"])
            found[bone] = _mul(_arc(_turn(carried, (1.0, 0.0, 0.0)), ears), carried)
        elif bone in AIMS:
            a, b = AIMS[bone]
            child = NEXT.get(bone.removeprefix("Left").removeprefix("Right"))
            side = "Left" if bone.startswith("Left") else "Right"
            rest = SKELETON[side + child][1] if child else (1.0 if side == "Left" else -1.0, 0.0, 0.0)
            found[bone] = _mul(_arc(_turn(carried, rest), _sub(seen[b], seen[a])), carried)
        else:
            found[bone] = carried
    return found


def bvh(frames: list[dict], fps: float) -> str:
    """The frames as a BVH file."""
    if not frames:
        raise ValueError("no person was found in the video")
    children = {name: [n for n, (p, _) in SKELETON.items() if p == name] for name in SKELETON}
    order: list[str] = []
    lines = ["HIERARCHY"]

    def write(name: str, depth: int) -> None:
        pad = "  " * depth
        order.append(name)
        offset = " ".join(f"{v:.4f}" for v in SKELETON[name][1])
        channels = "6 Xposition Yposition Zposition" if depth == 0 else "3"
        lines.extend([f"{pad}{'ROOT' if depth == 0 else 'JOINT'} {name}", pad + "{", f"{pad}  OFFSET {offset}",
                      f"{pad}  CHANNELS {channels} Zrotation Xrotation Yrotation"])
        for child in children[name]:
            write(child, depth + 1)
        if not children[name]:
            lines.extend([f"{pad}  End Site", pad + "  {", f"{pad}    OFFSET 0.0 0.05 0.0", pad + "  }"])
        lines.append(pad + "}")

    write("Hips", 0)
    lines.extend(["MOTION", f"Frames: {len(frames)}", f"Frame Time: {1 / fps:.6f}"])
    for seen in frames:
        world = rotations(seen)
        hips = _mid(seen["left_hip"], seen["right_hip"])
        height = hips[1] - min(seen["left_ankle"][1], seen["right_ankle"][1])
        row = ["0", f"{height:.4f}", "0"]
        for name in order:
            parent = SKELETON[name][0]
            local = _mul(_transpose(world[parent]) if parent else IDENTITY, world[name])
            row += [f"{v:.3f}" for v in _zxy(local)]
        lines.append(" ".join(row))
    return "\n".join(lines) + "\n"
