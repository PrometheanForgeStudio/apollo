"""Godot asset validation."""

import re
import shutil
import subprocess
import uuid
from pathlib import Path

from hephaestus.lib.paths import get_path


GODOT_PROJECT_DIR = get_path("godot_game")


def default_godot_bin() -> str:
    return shutil.which("godot") or "/opt/homebrew/bin/godot"


def check_godot_import(glb_path: Path, project_dir: Path = GODOT_PROJECT_DIR,
                       godot_bin: str | None = None) -> str:
    """Import a GLB with headless Godot; return the imported scene's file name.

    Raises RuntimeError when Godot did not import this very file. The GLB goes
    into a folder unique to this call and the result is read from the .import
    file Godot writes beside it, so an earlier import of a same-named model
    can't be mistaken for this one. Everything created here is removed again.
    """
    test_root = project_dir / "assets/test_import"
    test_dir = test_root / uuid.uuid4().hex
    test_dir.mkdir(parents=True)
    try:
        test_file = test_dir / glb_path.name
        shutil.copy2(glb_path, test_file)
        result = subprocess.run(
            [godot_bin or default_godot_bin(), "--headless", "--path", str(project_dir), "--import"],
            capture_output=True, text=True)
        # Progress bars fill the output; only the error lines say what went wrong.
        output = (result.stderr or "") + (result.stdout or "")
        log = "\n".join(line for line in output.splitlines() if "ERROR" in line)[-2000:] or output[-500:]
        if result.returncode != 0:
            raise RuntimeError(f"Godot import failed (exit {result.returncode}): {log}")

        sidecar = test_file.with_name(test_file.name + ".import")
        if not sidecar.exists():
            raise RuntimeError(f"Godot did not import {glb_path.name}: {log}")
        settings = sidecar.read_text()
        match = re.search(r'^path="res://(.+\.scn)"$', settings, re.MULTILINE)
        if re.search(r"^valid=false$", settings, re.MULTILINE) or not match:
            raise RuntimeError(f"Godot rejected {glb_path.name}: {log}")
        scene = project_dir / match.group(1)
        if not scene.exists():
            raise RuntimeError(f"Godot produced no scene for {glb_path.name}: {log}")
        return scene.name
    finally:
        _remove_test_import(test_dir, project_dir)


def _remove_test_import(test_dir: Path, project_dir: Path) -> None:
    for sidecar in test_dir.glob("*.import"):
        for rel in re.findall(r'"res://(\.godot/imported/[^"]+)"', sidecar.read_text()):
            imported = project_dir / rel
            imported.unlink(missing_ok=True)
            # Godot keeps "<name>-<hash>.md5" next to the imported file.
            imported.with_suffix(".md5").unlink(missing_ok=True)
    shutil.rmtree(test_dir, ignore_errors=True)
    try:
        test_dir.parent.rmdir()  # only when no other validation is using it
    except OSError:
        pass


def validate_godot_import(glb_path: Path, project_dir: Path = GODOT_PROJECT_DIR,
                          godot_bin: str | None = None) -> bool:
    """Validate a GLB imports correctly in Godot (headless)."""
    try:
        scene = check_godot_import(glb_path, project_dir, godot_bin)
    except (RuntimeError, OSError) as e:
        print(f"  ✗ {e}")
        return False
    print(f"  ✓ Godot import successful: {scene}")
    return True


def validate_all_models(models_dir: Path | None = None) -> int:
    """Validate all GLB files in a directory."""
    if models_dir is None:
        models_dir = get_path("generated") / "models"

    glb_files = sorted(models_dir.rglob("*.glb"))
    if not glb_files:
        print(f"No GLB files found in {models_dir}: nothing was validated")
        return 1

    failed = 0
    for glb in glb_files:
        print(f"Validating {glb.name}...")
        if not validate_godot_import(glb):
            failed += 1

    print(f"\nResults: {len(glb_files) - failed} passed, {failed} failed")
    return 1 if failed else 0


def handle_validate_godot(args) -> int:
    """Handle godot validation subcommand."""
    return validate_all_models()
