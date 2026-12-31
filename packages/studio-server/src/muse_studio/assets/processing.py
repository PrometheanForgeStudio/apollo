"""Commands that run Blender on a version: checks, conversions, build scripts."""

import json
import tempfile
from pathlib import Path
from typing import Any

from hephaestus_server.process import run_json
from muse_studio.assets.ids import (
    ASSET_ID,
    BUILD,
    PARAM_LIMIT,
    PIPELINE,
    SLOW,
    VERSION,
    check,
)
from muse_studio.host import host
from muse_studio.projects import Project


def check_version(
    project: Project,
    asset_id: str,
    version: str,
    kind: str,
    process: str = "fdm",
    azimuth: float = 0.0,
    elevation: float = 0.0,
    options_in: dict[str, Any] | None = None,
) -> dict:
    args = [check(ASSET_ID, asset_id, "asset id"), check(VERSION, version, "version")]
    options = [
        f"--kind={check(PIPELINE, kind, 'check')}",
        f"--process={check(PIPELINE, process, 'process')}",
        f"--azimuth={float(azimuth)}",
        f"--elevation={float(elevation)}",
    ]
    wanted = {k: v for k, v in (options_in or {}).items() if v not in (None, False, [], "")}
    for named in wanted.get("assembly", []):
        other, _, other_version = str(named).partition("/")
        check(ASSET_ID, other, "asset id")
        check(VERSION, other_version, "version")
    if wanted:
        text = json.dumps(wanted)
        if len(text) > PARAM_LIMIT:
            raise ValueError("too many options")
        options.append(f"--options={text}")
    return run_json(project, "asset", "check", *args, *options, timeout=SLOW)


def convert(
    project: Project,
    asset_id: str,
    version: str,
    to: str,
    formats: list[str] | None = None,
    finish: str | None = None,
    coupon: dict[str, Any] | None = None,
    max_texture: int | None = None,
) -> dict:
    args = [check(ASSET_ID, asset_id, "asset id"), check(VERSION, version, "version")]
    options = [f"--to={check(PIPELINE, to, 'format')}"]
    if formats:
        options.append("--formats=" + ",".join(check(PIPELINE, f, "format") for f in formats))
    if finish:
        options.append(f"--finish={finish[:100]}")
    given = {**(coupon or {}), "max_texture": max_texture}
    wanted = {k: v for k, v in given.items() if v not in (None, "", [])}
    if wanted:
        text = json.dumps(wanted)
        if len(text) > PARAM_LIMIT:
            raise ValueError("too many options")
        options.append(f"--options={text}")
    return run_json(project, "asset", "convert", *args, *options, timeout=SLOW)


def look_at_reference(project: Project, asset_id: str, box: list[float]) -> dict:
    text = ",".join(str(float(v)) for v in box)
    args = ["asset", "look", check(ASSET_ID, asset_id, "asset id"), f"--box={text}"]
    return run_json(project, *args, timeout=SLOW)


def build(project: Project, asset_id: str, name: str, code: str, start: str, look: bool) -> dict:
    """Run an agent's build script on the asset's work file, in a background Blender."""
    if start not in ("", "new"):
        check(VERSION, start, "version")
    with tempfile.TemporaryDirectory(prefix=f"{host().home}-build-") as folder:
        script = Path(folder) / "script.py"
        script.write_text(code, "utf-8")
        args = ["blender", check(ASSET_ID, asset_id, "asset id"), str(script)]
        args += [f"--name={name[:60]}"]
        args += [f"--start={start}"] if start else []
        args += [] if look else ["--no-look"]
        return run_json(project, *args, timeout=BUILD)
