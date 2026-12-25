"""Check what is really in the Unreal project against the asset budgets and the register."""

from typing import Any, Dict, List, Tuple

from tools.asset.glb import LIMITS
from tools.content.pipeline import unregistered_fab
from tools.unreal import EditorError, Op, run_or_raise

OURS = ("/Game/Props/", "/Game/Materials/", "/Game/Fab/")


def is_ours(path: str) -> bool:
    """Content we must keep in budget; Epic's samples are only reported."""
    return path.startswith(OURS) or path.rsplit("/", 1)[1].startswith("SK_")


def problems(survey: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    """(failures in our assets, notes about third-party samples)."""
    failures, notes = [f"{path}: does not load" for path in survey["broken"]], []
    texture_limit = LIMITS["hero prop"].texture_px
    for path, mesh in survey["meshes"].items():
        found = []
        if mesh["missing_materials"]:
            found.append(f"{mesh['missing_materials']} empty material slot(s)")
        if mesh["materials"] > LIMITS["hero prop"].materials and is_ours(path):
            found.append(f"{mesh['materials']} materials (limit {LIMITS['hero prop'].materials})")
        if mesh["kind"] == "StaticMesh":
            if mesh["triangles"] > LIMITS["hero prop"].triangles and not mesh["nanite"]:
                found.append(f"{mesh['triangles']:,} triangles without Nanite")
            if not mesh["collision"]:
                notes.append(f"{path}: no collision")
        elif not mesh["skeleton"]:
            found.append("no skeleton")
        (failures if is_ours(path) else notes).extend(f"{path}: {text}" for text in found)
    for path, size in survey["textures"].items():
        if size > texture_limit:
            (failures if is_ours(path) else notes).append(f"{path}: {size} px texture (limit {texture_limit})")
    return failures, notes


def handle_validate_unreal(args) -> int:
    try:
        op, = run_or_raise([Op("survey", {"folder": args.folder})])
    except EditorError as error:
        print(f"✗ {error}")
        return 1
    survey = op.result
    checked = len(survey["meshes"]) + len(survey["textures"]) + len(survey["broken"])
    if not checked:
        print(f"✗ no meshes or textures in {args.folder}: nothing was checked")
        return 1
    failures, notes = problems(survey)
    failures += [f"{path}: no row in the asset register" for path in unregistered_fab()]
    for note in notes[:20]:
        print(f"  ! {note}")
    if len(notes) > 20:
        print(f"  ! and {len(notes) - 20} more notes")
    for failure in failures:
        print(f"  ✗ {failure}")
    print(f"Results: {len(survey['meshes'])} meshes and {len(survey['textures'])} textures checked, "
          f"{len(failures)} problem(s)")
    return 1 if failures else 0
