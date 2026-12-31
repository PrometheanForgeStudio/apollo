"""Manifest management handler."""

import json
import argparse
from pathlib import Path
from typing import Dict, Any

from hephaestus.lib.paths import get_path


MANIFEST_DIRS = [
    get_path("manifests"),
    get_path("source_assets") / "manifests",
]


def ensure_manifest_dirs():
    for d in MANIFEST_DIRS:
        d.mkdir(parents=True, exist_ok=True)


def list_manifests() -> Dict[str, Path]:
    """List all manifest files."""
    manifests = {}
    for d in MANIFEST_DIRS:
        if d.exists():
            for f in d.glob("*.json"):
                manifests[f.stem] = f
    return manifests


def validate_manifest(manifest_path: Path) -> bool:
    """Validate manifest syntax and structure."""
    try:
        with open(manifest_path) as f:
            data = json.load(f)
        
        # Basic structure validation
        if "jobs" not in data:
            print(f"  ✗ Missing 'jobs' array")
            return False
        
        for i, job in enumerate(data["jobs"]):
            if "id" not in job:
                print(f"  ✗ Job {i}: missing 'id'")
                return False
            # Job type discriminator: most pipelines use 'type', image uses 'category'.
            if "type" not in job and "category" not in job:
                print(f"  ✗ Job {job.get('id', i)}: missing 'type'/'category'")
                return False
        
        print(f"  ✓ Manifest valid: {len(data['jobs'])} jobs")
        return True
        
    except json.JSONDecodeError as e:
        print(f"  ✗ Invalid JSON: {e}")
        return False


def create_manifest_template(domain: str, output_path: Path) -> bool:
    """Create a manifest template for any pipeline domain."""
    templates = {
        "asset": {
            "name": "Asset Batch",
            "description": "Generate props/characters",
            "jobs": [
                {"id": "prop_01", "type": "prop", "prompt": "a steampunk brass lantern", "output_name": "lantern_01"},
                {"id": "character_01", "type": "character", "prompt": "a steampunk knight", "output_name": "knight_01"}
            ]
        },
        "audio": {
            "name": "Audio Batch",
            "description": "Generate music and SFX",
            "jobs": [
                {"id": "mus_temple_base", "type": "music", "prompt": "Epic steampunk orchestral, 120 BPM, A minor, loopable", "duration": 45.0, "model": "ace-step-1.5", "bpm": 120, "key": "A minor", "output_name": "mus_temple_base"},
                {"id": "sfx_sword_swing", "type": "sfx", "prompt": "Heavy metal sword swing, sharp whoosh", "duration": 1.5, "model": "stable-audio-open-1.0", "variations": 5, "output_name": "sfx_sword_swing"}
            ]
        },
        "image": {
            "name": "Image Batch",
            "description": "Generate concepts, textures, UI, references",
            "jobs": [
                {"id": "concept_temple", "type": "concept", "prompt": "Steampunk Greek temple exterior", "model": "flux2-klein-4b", "width": 1024, "height": 1024, "steps": 8, "cfg": 3.5, "style": "steampunk_greek", "output_name": "concept_temple_exterior", "batch_size": 2},
                {"id": "tex_bronze", "type": "texture", "prompt": "Bronze material, aged patina", "model": "flux2-klein-4b", "width": 1024, "height": 1024, "steps": 4, "cfg": 3.5, "style": "pbr_material", "output_name": "tex_bronze", "batch_size": 1},
                {"id": "ui_health", "type": "ui", "prompt": "Health icon, bronze heart with gear", "model": "flux2-klein-4b", "width": 512, "height": 512, "steps": 4, "cfg": 3.5, "style": "ui_icon", "output_name": "ui_health_icon", "batch_size": 1}
            ]
        },
        "level": {
            "name": "Level Batch",
            "description": "Room templates and dungeon graph",
            "jobs": [
                {"id": "room_combat_01", "type": "room_template", "room_template": {"id": "room_combat_01", "name": "Combat Room", "room_type": "combat", "dimensions": [12, 6, 12], "grid_bounds": [0, 0, 12, 12]}},
                {"id": "dungeon_aries", "type": "dungeon", "dungeon": {"id": "aries_temple", "name": "Aries Temple", "theme": "aries"}},
                {"id": "validate_aries", "type": "validate", "config_overrides": {"dungeon_id": "aries_temple"}},
                {"id": "playtest_aries", "type": "playtest", "config_overrides": {"dungeon_id": "aries_temple", "runs": 50}}
            ]
        },
        "animation": {
            "name": "Animation Batch",
            "description": "Rig standards, clips, graphs, retarget",
            "jobs": [
                {"id": "rig_humanoid", "type": "rig", "rig_standard": {"id": "humanoid_standard", "name": "Standard Humanoid"}},
                {"id": "clip_attack_1", "type": "clip", "clip": {"id": "atlas_attack_1", "name": "Attack 1", "animation_type": "combat", "loop_mode": "once", "source_frame_start": 1, "source_frame_end": 30}},
                {"id": "graph_atlas", "type": "graph", "config_overrides": {"character_id": "atlas", "states": [{"name": "idle", "clip": "atlas_idle"}]}},
                {"id": "export_unreal", "type": "export_unreal", "config_overrides": {"character_id": "atlas"}}
            ]
        },
        "vfx": {
            "name": "VFX Batch",
            "description": "Particles, shaders, trails",
            "jobs": [
                {"id": "steam_vent", "type": "particle", "effect": {"id": "steam_vent", "name": "Steam Vent", "vfx_type": "particle", "lifetime": 2.0, "spawn_rate": 50.0, "max_particles": 200, "emitter_shape": "cone", "color_ramp": [[0.0, [0.9, 0.85, 0.8, 0.6]], [1.0, [0.6, 0.55, 0.5, 0.0]]], "size_ramp": [[0.0, 0.2], [1.0, 1.5]], "blend_mode": "additive", "tags": ["steam", "environment"]}},
                {"id": "dissolve_shader", "type": "shader", "shader": {"id": "dissolve_bronze", "name": "Bronze Dissolve", "shader_type": "dissolve"}},
                {"id": "validate_vfx", "type": "validate"}
            ]
        },
        "shader": {
            "name": "Shader Batch",
            "description": "Material templates, permutations, texture packing",
            "jobs": [
                {"id": "bronze_gear", "type": "template", "template": {"id": "bronze_gear", "name": "Bronze Gear", "domain": "spatial", "blend_mode": "opaque", "base_color": [0.78, 0.62, 0.31, 1.0], "metallic": 0.9, "roughness": 0.3, "use_albedo_texture": True, "use_normal_texture": True, "use_arm_texture": True}},
                {"id": "permutations", "type": "permutations", "config_overrides": {"template_id": "bronze_gear"}},
                {"id": "pack_textures", "type": "pack_textures", "config_overrides": {"packings": ["ARM", "NormalHeight"]}},
                {"id": "validate", "type": "validate"},
                {"id": "export_unreal", "type": "export_unreal"}
            ]
        },
        "physics": {
            "name": "Physics Batch",
            "description": "Collision meshes, materials, navmesh, layers, ragdoll",
            "jobs": [
                {"id": "collision_pillar", "type": "collision", "collision_mesh": {"id": "pillar_a", "name": "Pillar A", "source_mesh": "mdl_pillar_a.glb", "collision_type": "convex_decomposition", "max_hulls": 8}},
                {"id": "material_stone", "type": "material", "material": {"id": "stone", "name": "Stone", "preset": "stone"}},
                {"id": "navmesh_aries", "type": "navmesh", "navmesh": {"id": "aries", "name": "Aries Temple", "region": "aries", "agent_height": 1.8, "agent_radius": 0.4}},
                {"id": "layers", "type": "layers"},
                {"id": "ragdoll_atlas", "type": "ragdoll", "ragdoll": {"id": "atlas", "character_id": "atlas", "total_mass": 75.0}},
                {"id": "ccd_projectiles", "type": "ccd", "config_overrides": {"objects": [{"name": "player_sword", "max_speed": 50.0, "collision_shape": "capsule"}]}},
                {"id": "validate", "type": "validate"},
                {"id": "export_unreal", "type": "export_unreal"}
            ]
        },
        "dialogue": {
            "name": "Dialogue Batch",
            "description": "Ink/Yarn compilation, VO manifests, subtitles, localization",
            "jobs": [
                {"id": "compile_melitta", "type": "compile", "script": {"id": "melitta_shop", "name": "Melitta Shop", "format": "ink", "source_path": "dialogue/melitta.ink"}},
                {"id": "vo_manifest", "type": "vo_manifest", "config_overrides": {"script_id": "melitta_shop"}},
                {"id": "subtitles", "type": "subtitles", "config_overrides": {"script_id": "melitta_shop"}},
                {"id": "localize", "type": "localize", "config_overrides": {"script_id": "melitta_shop"}},
                {"id": "export_unreal", "type": "export_unreal"}
            ]
        },
        "ui": {
            "name": "UI Batch",
            "description": "Design system, components, layouts, animations",
            "jobs": [
                {"id": "design_system", "type": "design_system", "tokens": {"id": "steampunk_greek", "name": "Steampunk Greek", "colors": {"primary": "#C8A050FF", "background": "#1A1510FF"}}},
                {"id": "health_bar", "type": "component", "component": {"id": "health_bar", "name": "Health Bar", "component_type": "hud_element", "anchor_preset": "bottom_left", "size": [200, 24]}},
                {"id": "hud_layout", "type": "layout", "layout": {"id": "hud_main", "name": "Main HUD", "screen_size": [1920, 1080]}},
                {"id": "animations", "type": "animation", "animation": {"id": "fade_in", "name": "Fade In", "animation_type": "tween", "target_property": "modulate:a", "from_value": 0.0, "to_value": 1.0, "duration": 0.3}},
                {"id": "validate", "type": "validate", "config_overrides": {"check": "both"}}
            ]
        },
        "optimize": {
            "name": "Optimization Batch",
            "description": "LODs, texture compression, profiling, budget validation",
            "jobs": [
                {"id": "lod_drone", "type": "lod", "lod_config": {"id": "forge_drone", "name": "Forge Drone", "source_mesh": "forge_drone.glb", "levels": [{"screen_size": 0.5, "target_triangles": 2000}, {"screen_size": 0.25, "target_triangles": 500}]}},
                {"id": "texture_bronze", "type": "texture", "texture_job": {"id": "tex_bronze", "source_path": "tex_bronze.png", "target_format": "BC7", "generate_mipmaps": True}},
                {"id": "profile_aries", "type": "profile", "profile_session": {"id": "aries_profile", "name": "Aries Profile", "scene": "aries_antechamber", "duration_seconds": 30.0}},
                {"id": "budget_check", "type": "budget", "config_overrides": {"metrics": {"avg_frame_ms": 18, "draw_calls": 1200}}},
                {"id": "report", "type": "report"}
            ]
        },
        "build": {
            "name": "Build Batch",
            "description": "Version, export, package, deploy",
            "jobs": [
                {"id": "bump_version", "type": "version", "config_overrides": {"bump": "patch"}},
                {"id": "build_windows", "type": "unreal_build", "platform": "windows", "build_type": "shipping"},
                {"id": "package_windows", "type": "package", "config_overrides": {"platform": "windows"}},
                {"id": "deploy_itch", "type": "deploy_itch", "config_overrides": {"channel": "alpha", "build_path": "builds/unreal/windows"}},
                {"id": "verify", "type": "verify"}
            ]
        },
        "test": {
            "name": "Test Batch",
            "description": "Unit, integration, gameplay, benchmarks, playtests",
            "jobs": [
                {"id": "discover", "type": "discover"},
                {"id": "unit_tests", "type": "unit", "config_overrides": {"tags": ["core"]}},
                {"id": "integration_tests", "type": "integration"},
                {"id": "gameplay_tests", "type": "gameplay"},
                {"id": "benchmark", "type": "benchmark", "benchmark": {"id": "bench_1", "name": "Benchmark", "scene": "aries_antechamber", "duration_seconds": 30.0}},
                {"id": "playtest", "type": "playtest", "playtest": {"id": "pt_1", "name": "Playtest", "level": "aries_temple", "duration_seconds": 300.0}},
                {"id": "stress", "type": "stress"},
                {"id": "report", "type": "report"}
            ]
        },
        "localization": {
            "name": "Localization Batch",
            "description": "Extract, export, font atlases, package",
            "jobs": [
                {"id": "extract", "type": "extract"},
                {"id": "export", "type": "export", "config_overrides": {"formats": ["csv", "po", "json"]}},
                {"id": "validate", "type": "validate"},
                {"id": "font_atlas_en", "type": "font_atlas", "config_overrides": {"language": "en"}},
                {"id": "font_atlas_ja", "type": "font_atlas", "config_overrides": {"language": "ja"}},
                {"id": "package", "type": "package"}
            ]
        }
    }
    
    if domain not in templates:
        print(f"Unknown domain: {domain}")
        print(f"Available domains: {', '.join(sorted(templates.keys()))}")
        return False
    
    template = templates[domain]
    with open(output_path, "w") as f:
        json.dump(template, f, indent=2)
    print(f"Created template: {output_path}")
    return True


def handle_manifest(args) -> int:
    """Handle manifest subcommands."""
    ensure_manifest_dirs()
    
    if args.manifest_cmd == "list":
        manifests = list_manifests()
        if not manifests:
            print("No manifests found")
        else:
            for name, path in manifests.items():
                print(f"  {name}: {path}")
        return 0
    
    elif args.manifest_cmd == "validate":
        manifest_path = Path(args.manifest)
        return 0 if validate_manifest(manifest_path) else 1
    
    elif args.manifest_cmd == "create":
        domain = getattr(args, 'pipeline_domain', 'asset')
        output = getattr(args, 'output', None)
        if output is None:
            output = Path(f"{domain}_manifest.json")
        return 0 if create_manifest_template(domain, Path(output)) else 1
    
    return 1