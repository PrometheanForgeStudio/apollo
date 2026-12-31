"""The motion stages and parameters that characters and animation share."""

from __future__ import annotations

import re

from hephaestus.pipeline import ParamSpec, Stage
from muse.pipelines.params import positive_number, is_yes
from muse.models.kiln_rig import provider as kiln_rig


def chosen_motions(p: dict, animal: bool) -> str:
    """The motions asked, checked against what the rig can have, as one comma list."""
    names = [m.strip() for m in str(p.get("motions") or "").split(",") if m.strip()]
    known = set(kiln_rig.GAITS) if animal else set(kiln_rig.catalogue())
    other = sorted(set(names) - known)
    if other and animal:
        raise ValueError(f"a four-legged animal has idle and walk, not {', '.join(other)}")
    if other:
        raise ValueError(f"no preset motion {', '.join(other)}; there are {', '.join(sorted(known))}")
    if len(set(names)) != len(names):
        raise ValueError("a motion is asked twice")
    return ",".join(names)


def animate_stage(p: dict, mesh: str, motions: str, animal: bool) -> Stage:
    params: dict = {"motions": motions}
    if animal:
        period = positive_number(p, "period", None, whole=True)
        lid = str(p.get("lid_blink") or "").strip()
        if lid and not re.fullmatch(r"[XYZ]:-?\d+(\.\d+)?", lid):
            raise ValueError("lid_blink is the closing axis and angle of the eyelid bones, like Y:114")
        params |= {
            "period": period,
            "stride": positive_number(p, "stride", None),
            "crouch": positive_number(p, "crouch", None),
            "lid_blink": lid,
        }
    else:
        take = str(p.get("take") or "A").upper()
        if take not in ("A", "B"):
            raise ValueError(f"take must be A or B, not {take!r}")
        no_fix = ",".join(n.strip() for n in str(p.get("no_fix") or "").split(",") if n.strip())
        if set(no_fix.split(",")) - {"", "feet", "arms"}:
            raise ValueError("no_fix is feet, arms or both")
        params |= {
            "speed": positive_number(p, "speed", 1.0),
            "take": take,
            "loop": "yes" if is_yes(p, "loop", "yes") else "no",
            "no_fix": no_fix,
            **{name: "yes" if is_yes(p, name, "no") else "no" for name in ("stiff_fingers", "calm", "blink")},
        }
    return Stage(
        "animate",
        capability="mesh.animate.quadruped" if animal else "mesh.animate",
        provider="kiln-quadruped" if animal else "kiln-motions",
        title="Walk and idle cycles" if animal else "Play preset motions",
        inputs={"mesh": mesh},
        params=params,
        marks="processed",
        timeout_s=1800,
    )


def text_stage(p: dict, mesh: str, prompts: list[str]) -> Stage:
    params = {
        "prompts": "\n".join(prompts),
        "reps": positive_number(p, "text_reps", 4, whole=True),
        "take": positive_number(p, "text_take", 1, whole=True),
        "seed": None if p.get("text_seed") in (None, "") else int(p["text_seed"]),
        "cfg": positive_number(p, "text_cfg", None),
        "loop": "yes" if is_yes(p, "text_loop", "yes") else "no",
        "annotation": str(p.get("text_annotation") or "").strip(),
        "force": "yes" if is_yes(p, "force", "no") else "no",
    }
    return Stage(
        "animate",
        capability="mesh.animate.text",
        provider="unimate",
        title="Motion from the description",
        inputs={"mesh": mesh},
        params=params,
        marks="generated",
        timeout_s=7200,
    )


MOTION_PARAMS = (
    ParamSpec(
        "loop",
        "Seamless loops",
        "choice",
        "yes",
        ["yes", "no"],
        help="also cut each repeating preset into an in-place _loop clip",
    ),
    ParamSpec("speed", "Motion speed", "number", None, help="above 1 plays faster; empty is 1"),
    ParamSpec("take", "Take", "choice", "A", ["A", "B"], help="each preset was made twice"),
    ParamSpec("stiff_fingers", "Stiff fingers", "choice", "no", ["no", "yes"]),
    ParamSpec(
        "calm",
        "Calmer gait",
        "choice",
        "no",
        ["no", "yes"],
        help="less hip and head swing in walk, run and sneak, for a big head",
    ),
    ParamSpec("blink", "Blink", "choice", "no", ["no", "yes"], help="humanoid: needs bones LeftEye and RightEye"),
    ParamSpec("no_fix", "Skip corrections", "text", None, help="feet, arms or feet,arms: to compare"),
    ParamSpec("period", "Gait period (frames)", "number", None, help="quadruped: frames of a walk cycle, 32"),
    ParamSpec("stride", "Stride", "number", None, help="quadruped: share of the body length"),
    ParamSpec("crouch", "Crouch", "number", None, help="quadruped: share of a leg the hips drop"),
    ParamSpec("lid_blink", "Eyelid closing", "text", None, help="quadruped: axis and angle, e.g. Y:114"),
)
