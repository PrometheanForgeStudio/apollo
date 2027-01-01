"""Apollo's profile: its assets, and which files its steps read (see `hephaestus.profile`)."""

from __future__ import annotations

import json
import struct
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import unquote

from apollo_games import engines
from muse import quality
from hephaestus.pipeline import PlanError, Stage
from muse import publish
from muse.pipelines.steps.copy_model import copy_model
from hephaestus.profile import Profile
from muse.providers.importer import MODELS


def _glb_uris(path: Path) -> list[str]:
    """The files a GLB says it needs beside itself."""
    with open(path, "rb") as f:
        head = f.read(20)
        if len(head) < 20 or head[:4] != b"glTF" or head[16:20] != b"JSON":
            raise ValueError(f"{path.name} is not a GLB")
        doc = json.loads(f.read(struct.unpack("<I", head[12:16])[0]).rstrip(b" \x00"))
    return [
        str(item["uri"])
        for key in ("buffers", "images")
        for item in doc.get(key) or []
        if item.get("uri") and not str(item["uri"]).startswith("data:")
    ]


def files_read(stage: Stage) -> Iterator[Path]:
    """Other model formats than GLB name files of their own, which Blender would follow anywhere,
    so they are left to the command line."""
    # These two read files of their own choosing, so a run from the web cannot give them any.
    if stage.capability == "mesh.generate.addon" and str(stage.params.get("inputs") or "").strip():
        raise PlanError(f"{stage.id}: an add-on's inputs can name any file; run it from the command line")
    if stage.capability == "mesh.compile.from-text" and stage.params.get("source"):
        raise PlanError(f"{stage.id}: a Kiln source file is compiled as written; run it from the command line")
    copied = stage.builtin is copy_model and not stage.params.get("from_asset") and stage.params.get("path")
    if stage.capability != "source.import" and not copied:
        return
    path = Path(str(stage.params.get("path") or "")).expanduser().resolve()
    yield path
    suffix = path.suffix.lower()
    if suffix in MODELS and suffix != ".glb":
        raise PlanError(
            f"{stage.id}: a {suffix} file can name files anywhere; use a .glb, or run it from the command line"
        )
    if suffix == ".glb" and path.is_file():
        try:
            uris = _glb_uris(path)
        except (ValueError, OSError) as e:
            raise PlanError(f"{stage.id}: {e}") from None
        for uri in uris:
            yield path.parent / unquote(uri)


def delivery(params: dict, mesh: str, *, slow_check: bool = False, **options) -> list[Stage]:
    """The check in the game engine of the run, and the package for it."""
    engine = engines.get(params.get("engine") or "godot")
    if slow_check and engine.id in ("godot", "unreal", "unity"):
        options["timeout_s"] = 900
    return engines.engine_tail_stages(engine, params, mesh, **options)


def templates() -> dict:
    # Imported on first use: the templates build on the workflow package, which reads this profile.
    from apollo_games.game_templates import GAME_TEMPLATES
    from apollo_games.guided_templates import GUIDED_TEMPLATES
    from apollo_games.skill_templates import SKILL_TEMPLATES

    return {**GUIDED_TEMPLATES, **GAME_TEMPLATES, **SKILL_TEMPLATES}


PROFILE = Profile(
    categories=("prop", "environment", "character", "sprite", "texture", "ui", "audio", "music", "vfx", "other"),
    engines=("godot", "unreal", "unity", "generic"),
    choices={"kind": quality.KINDS, "target": quality.TARGETS, "tier": quality.TIERS},
    files_read=files_read,
    node_catalogs=("muse.workflow.catalog", "apollo_games.workflow.game_catalog"),
    asset_commands=("apollo_games.cli.asset.game",),
    delivery=delivery,
    provider_packages=("muse.providers", "muse.models", "apollo_games.providers"),
    command_packages=("muse.cli",),
    project_folder=publish.project_folder,
    component_packages=("muse.components", "muse.models", "apollo_games.components"),
    launch_folder=Path(__file__).resolve().parents[3] / "pipeline",
    code_packages=("hephaestus", "muse", "apollo_games"),
    project_config=Path(__file__).resolve().parents[3] / "pipeline" / "tools" / "config" / "project.json",
    env_file=Path(__file__).resolve().parents[4] / ".env.local",  # the file Next.js also reads
    templates=templates,
)
