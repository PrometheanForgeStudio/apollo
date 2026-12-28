"""Godot 4, headless: does the engine import the GLB, and does the scene load?

Godot's exit code is not trusted (4.7.2 exits 0 when an import fails), so the check reads the
importer log, looks for the imported scene under .godot/imported/, then loads it with a GDScript
that prints one JSON line.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from functools import lru_cache

from tools.core import locate, procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

PROJECT = """config_version=5

[application]
config/name="apollo-import-check"
"""

CHECK_GD = """extends SceneTree

func _walk(n: Node, out: Dictionary) -> void:
	if n is MeshInstance3D:
		out["meshes"] += 1
		var m := (n as MeshInstance3D).mesh
		if m:
			var aabb: AABB = (n as MeshInstance3D).global_transform * m.get_aabb()
			out["aabb"].append([aabb.position.x, aabb.position.y, aabb.position.z, aabb.size.x, aabb.size.y, aabb.size.z])
			out["surfaces"] += m.get_surface_count()
	if n is Skeleton3D:
		out["skeletons"] += 1
	if n is AnimationPlayer:
		out["animations"] += (n as AnimationPlayer).get_animation_list().size()
	for c in n.get_children():
		_walk(c, out)

func _init() -> void:
	var out := {"loaded": false, "meshes": 0, "surfaces": 0, "skeletons": 0, "animations": 0, "aabb": []}
	var res = load("res://asset.glb")
	if res is PackedScene:
		var inst: Node = (res as PackedScene).instantiate()
		if inst:
			out["loaded"] = true
			root.add_child(inst)
			_walk(inst, out)
	print("APOLLO_GODOT " + JSON.stringify(out))
	quit()
"""

RESOURCE_GD = """extends SceneTree

func _size(t: Texture2D) -> Array:
	return [t.get_width(), t.get_height()] if t else []

func _init() -> void:
	var out := {"loaded": false}
	for name in DirAccess.get_files_at("res://assets/asset"):
		if not name.ends_with(".tres"):
			continue
		var res = load("res://assets/asset/" + name)
		if res == null:
			continue
		out["loaded"] = true
		out["class"] = res.get_class()
		if res is TileSet:
			var source := (res as TileSet).get_source(0) as TileSetAtlasSource
			out["tiles"] = source.get_tiles_count() if source and source.texture else 0
			out["tile_size"] = [res.tile_size.x, res.tile_size.y]
		if res is StandardMaterial3D:
			out["albedo"] = _size(res.albedo_texture)
			out["normal"] = _size(res.normal_texture)
			out["roughness"] = _size(res.roughness_texture)
	print("APOLLO_GODOT " + JSON.stringify(out))
	quit()
"""

GODOT_LICENCE = LicenceRecord(
    "Godot Engine", "not-applicable", code_licence="MIT",
    output_terms="Godot claims no rights over your content", source_url="https://godotengine.org/license/",
    verified_on="2026-12-18")


def godot_exe() -> str | None:
    return locate.find("godot", env_var="APOLLO_GODOT", aliases=("godot4",))


@lru_cache(maxsize=4)
def _version(exe: str) -> str | None:
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=60).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return out.splitlines()[-1] if out else None


class GodotImport(Provider):
    id = "godot-import"
    name = "Godot import check"
    kind = "engine"
    homepage = "https://godotengine.org/"
    capabilities = [Capability("engine.import-check.godot",
                               "Import the GLB into a scratch Godot 4 project headless, then load and measure the scene",
                               inputs={"mesh": "mesh.glb"}, outputs={"report": "report.json"}),
                    Capability("engine.import-check.godot-resource",
                               "Load a tileset or material, with its pictures, in a scratch Godot 4 project",
                               inputs={"resource": "text.plain"}, outputs={"report": "report.json"})]
    requirements = Requirements(min_memory_gb=2, evidence="Godot 4 headless; CPU only")
    licences = [GODOT_LICENCE]

    def detect(self) -> ProviderStatus:
        exe = godot_exe()
        if not exe:
            return ProviderStatus(False, missing=["Godot 4 not found (install Godot 4.3+ or set APOLLO_GODOT)"])
        version = _version(exe)
        if not version or not re.match(r"4\.", version):
            return ProviderStatus(False, version, exe, [f"needs Godot 4.x; found {version or 'unknown'}"])
        return ProviderStatus(True, version, exe, message=f"Godot {version}")

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        project = ctx.work_dir / "godot-project"
        project.mkdir(parents=True, exist_ok=True)
        (project / "project.godot").write_text(PROJECT)
        resource = ctx.capability == "engine.import-check.godot-resource"
        if resource:
            # A folder down, as in a game: the resource must find its pictures beside itself.
            folder = project / "assets" / "asset"
            folder.mkdir(parents=True, exist_ok=True)
            for path in ctx.inputs.values():
                shutil.copy2(path, folder / path.name)
        else:
            shutil.copy2(ctx.inputs["mesh"], project / "asset.glb")
        (project / "apollo_check.gd").write_text(RESOURCE_GD if resource else CHECK_GD)
        import_log = ctx.work_dir / "godot-import.log"
        load_log = ctx.work_dir / "godot-load.log"
        procs.run([status.location, "--headless", "--path", project, "--import"], import_log,
                  timeout_s=ctx.timeout_s or 600, cancelled=ctx.cancelled)
        procs.run([status.location, "--headless", "--path", project, "--script", "res://apollo_check.gd"], load_log,
                  timeout_s=ctx.timeout_s or 300, cancelled=ctx.cancelled)
        import_text = import_log.read_text(errors="replace")
        load_text = load_log.read_text(errors="replace")
        imported = sorted(p.name for p in (project / ".godot" / "imported").glob("asset.glb-*.scn")) \
            if (project / ".godot" / "imported").is_dir() else []
        result = None
        for line in load_text.splitlines():
            if line.startswith("APOLLO_GODOT "):
                result = json.loads(line[len("APOLLO_GODOT "):])
        errors = [ln.strip() for ln in (import_text + load_text).splitlines() if ln.strip().startswith(("ERROR", "SCRIPT ERROR"))]
        report = {"godot": status.version, "imported_files": imported, "load": result, "errors": errors}
        out = ctx.work_dir / "godot-report.json"
        out.write_text(json.dumps(report, indent=2))
        with open(ctx.log, "a", encoding="utf-8") as f:
            f.write(import_text + load_text)
        return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=report)
