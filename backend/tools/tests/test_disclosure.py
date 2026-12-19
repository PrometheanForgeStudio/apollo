"""Steam AI-content disclosure (Milestone D9). Fixtures live in a temp library; no downloads."""

import json
import tempfile
import unittest
from pathlib import Path

from tools.core.assets import Library
from tools.core.disclosure import asset_disclosure, library_disclosure, disclosure_markdown


def _write_version(lib: Library, asset_id: str, version: str, record: dict) -> None:
    vdir = lib.version_dir(asset_id, version)
    vdir.mkdir(parents=True, exist_ok=True)
    record["schema"] = "apollo.version/1"
    record["asset_id"] = asset_id
    record["version"] = version
    lib.save_version(record)


def _write_asset(lib: Library, asset_id: str, name: str, category: str = "prop",
                 engine: str = "godot", versions=None) -> None:
    adir = lib.asset_dir(asset_id)
    adir.mkdir(parents=True, exist_ok=True)
    (adir / "asset.json").write_text(json.dumps({
        "schema": "apollo.asset/1",
        "id": asset_id,
        "name": name,
        "category": category,
        "engine": engine,
        "brief": "",
        "tags": [],
        "created_at": "2026-12-18T00:00:00Z",
        "updated_at": "2026-12-18T00:00:00Z",
        "versions": [v["version"] for v in (versions or [])],
        "latest": (versions or [{}])[-1].get("version") if versions else None,
    }, indent=2))
    for v in (versions or []):
        _write_version(lib, asset_id, v["version"], v)


def _stage(provider, provider_name, provider_version, capability, marks=None,
           remote=False, model=None, inputs=None, optional=False, params=None) -> dict:
    return {
        "id": provider.replace("-", "_"),
        "title": provider_name,
        "capability": capability,
        "params": params or {},
        "inputs": inputs or {},
        "optional": optional,
        "marks": marks,
        "provider": provider,
        "provider_name": provider_name,
        "provider_version": provider_version,
        "remote": remote,
        "licences": [],
    }


def _artifact(stage_id, name, kind, provider, model, licence) -> dict:
    return {
        "name": name, "kind": kind,
        "path": f"stages/{stage_id}/{name}",
        "sha256": "deadbeef", "bytes": 100, "stage": stage_id,
        "provider": provider, "provider_version": None, "model": model, "seed": None,
        "parents": [], "licence": licence, "created_at": "2026-12-18T00:00:00Z",
    }


def _licence(classification="unknown", components=None, blocked=False, conditions=None) -> dict:
    return {
        "classification": classification,
        "blocked": blocked,
        "conditions": conditions or [],
        "components": components or [],
    }


def _comp(component, classification, code_licence=None, weights_licence=None,
          output_terms=None, conditions=None) -> dict:
    return {
        "component": component, "classification": classification,
        "code_licence": code_licence, "weights_licence": weights_licence,
        "output_terms": output_terms, "source_url": "https://example.com",
        "verified_on": "2026-12-18", "conditions": conditions or [], "notes": None,
    }


class DisclosureTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.lib = Library(self.tmp)

    def _exported_ai_asset(self):
        # An exported prop whose source stage is Pixal3D (generative AI), processed by Blender
        # (deterministic tool), engine-verified by Godot. Imported file licence is unknown.
        import_lic = _licence("unknown", components=[_comp("imported file lantern.png", "unknown")])
        pixal_lic = _licence("conditional",
                             components=[_comp("Pixal3D weights", "commercial-clear", "MIT", "MIT"),
                                         _comp("DINOv3 encoder", "conditional", weights_licence="DINOv3 License",
                                               conditions=["Show 'Built with DINOv3'"]),
                                         _comp("imported file lantern.png", "unknown")],
                             conditions=["Show 'Built with DINOv3'"])
        blender_lic = _licence("not-applicable", components=[_comp("Blender", "not-applicable", "GPL-2.0-or-later")])
        versions = [{
            "version": "v0001",
            "pipeline": "prop-3d",
            "status": "completed",
            "level": "exported",
            "exported": True,
            "created_at": "2026-12-18T17:29:48Z",
            "ended_at": "2026-12-18T17:39:52Z",
            "plan": [
                _stage("file-import", "Import a file", "builtin", "source.import", inputs={}),
                _stage("assetfurnace-pixal3d", "Pixal3D via AssetFurnace", "0.7.0",
                       "mesh.generate.from-image", marks="generated", model="pixal3d-sv-q8_0-v1",
                       inputs={"image": "reference:source"}),
                _stage("gltf-inspect", "GLB inspector (built in)", "1", "mesh.inspect",
                       inputs={"mesh": "source:mesh"}),
                _stage("blender-process", "Blender mesh processing", "5.3.0", "mesh.process",
                       marks="processed", inputs={"mesh": "source:mesh"}),
                _stage("apollo", "Validate (prop-3d profile)", None, None, marks="validated",
                       inputs={"mesh": "process:mesh"}),
                _stage("godot-import", "Godot import check", "4.7.2", "engine.import-check.godot",
                       marks=None, optional=True, inputs={"mesh": "process:mesh"}),
                _stage("apollo", "Check the Godot import", None, None, marks="engine-verified",
                       optional=True, inputs={"godot": "engine-import:report", "mesh": "process:mesh"}),
                _stage("apollo", "Package for the engine", None, None, marks="exported",
                       params={"main": "process:mesh"}),
            ],
            "artifacts": {
                "source:mesh": _artifact("source", "pixal3d.glb", "mesh.glb", "assetfurnace-pixal3d",
                                         "pixal3d-sv-q8_0-v1", pixal_lic),
                "process:mesh": _artifact("process", "processed.glb", "mesh.glb", "blender-process",
                                          None, blender_lic),
                "package:mesh": _artifact("package", "lantern-prop.glb", "mesh.glb", "apollo",
                                          None, _licence("unknown")),
            },
            "licence": pixal_lic,
            "validation": {"profile": "prop-3d", "passed": True, "counts": {"error": 0, "warning": 0, "info": 4}},
            "engine_validation": {"engine": "godot", "passed": True, "counts": {"error": 0, "warning": 1}},
            "main_artifact": "process:mesh",
        }]
        _write_asset(self.lib, "lantern-prop-076553", "lantern prop", versions=versions)

    def test_exported_asset_with_generative_ai_reports_ai_and_tools(self):
        self._exported_ai_asset()
        report = asset_disclosure("lantern-prop-076553", library=self.lib)
        self.assertEqual(report["schema"], "apollo.disclosure/1")
        self.assertEqual(report["asset"]["id"], "lantern-prop-076553")
        self.assertEqual(len(report["exported_versions"]), 1)
        v = report["exported_versions"][0]
        self.assertTrue(v["exported"])
        self.assertTrue(v["generative_ai"])
        self.assertEqual(v["level"], "exported")
        ai = {p["provider"] for p in v["ai_providers"]}
        self.assertIn("assetfurnace-pixal3d", ai)
        pixal = next(p for p in v["ai_providers"] if p["provider"] == "assetfurnace-pixal3d")
        self.assertEqual(pixal["model"], "pixal3d-sv-q8_0-v1")
        tools = {t["provider"] for t in v["tools"]}
        self.assertIn("blender-process", tools)
        self.assertIn("godot-import", tools)
        self.assertIn("file-import", tools)
        self.assertNotIn("assetfurnace-pixal3d", tools)
        sm = report["summary"]
        self.assertTrue(sm["any_generative_ai"])
        self.assertTrue(sm["steam_ai_disclosure_required"])

    def test_non_exported_version_is_skipped(self):
        self._exported_ai_asset()
        # Add a non-exported draft version
        draft = {
            "version": "v0000", "pipeline": "prop-3d", "status": "draft", "level": "draft",
            "exported": False, "created_at": "2026-12-18T00:00:00Z", "plan": [], "artifacts": {},
            "licence": _licence("unknown"), "main_artifact": None,
        }
        _write_version(self.lib, "lantern-prop-076553", "v0000", draft)
        asset = self.lib.get("lantern-prop-076553")
        asset["versions"] = ["v0000", "v0001"]
        self.lib.save(asset)
        report = asset_disclosure("lantern-prop-076553", library=self.lib)
        self.assertEqual([v["version"] for v in report["exported_versions"]], ["v0001"])

    def test_deterministic_only_asset_requires_no_steam_disclosure(self):
        blender_lic = _licence("not-applicable", components=[_comp("Blender", "not-applicable", "GPL-2.0-or-later")])
        versions = [{
            "version": "v0001", "pipeline": "prop-3d", "status": "completed", "level": "exported",
            "exported": True, "created_at": "2026-12-18T00:00:00Z", "ended_at": "2026-12-18T00:01:00Z",
            "plan": [
                _stage("blender-procedural", "Blender procedural prop", "5.3.0", "mesh.generate.from-procedure",
                       marks="generated"),
                _stage("blender-process", "Blender mesh processing", "5.3.0", "mesh.process",
                       marks="processed"),
                _stage("apollo", "Package for the engine", None, None, marks="exported"),
            ],
            "artifacts": {
                "process:mesh": _artifact("process", "processed.glb", "mesh.glb", "blender-process",
                                          None, blender_lic),
            },
            "licence": blender_lic,
            "main_artifact": "process:mesh",
        }]
        _write_asset(self.lib, "crate-0001", "crate", versions=versions)
        report = asset_disclosure("crate-0001", library=self.lib)
        self.assertFalse(report["summary"]["any_generative_ai"])
        self.assertFalse(report["summary"]["steam_ai_disclosure_required"])
        v = report["exported_versions"][0]
        self.assertFalse(v["generative_ai"])
        self.assertEqual(len(v["ai_providers"]), 0)
        tools = {t["provider"] for t in v["tools"]}
        self.assertIn("blender-procedural", tools)
        self.assertIn("blender-process", tools)

    def test_blocked_licence_is_flagged(self):
        blocked_lic = _licence("non-commercial", blocked=True,
                               components=[_comp("Some model", "non-commercial",
                                                 code_licence="CC-BY-NC", output_terms="non-commercial only")])
        versions = [{
            "version": "v0001", "pipeline": "prop-3d", "status": "completed", "level": "exported",
            "exported": True, "created_at": "2026-12-18T00:00:00Z", "ended_at": "2026-12-18T00:01:00Z",
            "plan": [_stage("blender-procedural", "Blender procedural prop", "5.3.0",
                            "mesh.generate.from-procedure", marks="generated")],
            "artifacts": {
                "process:mesh": _artifact("process", "processed.glb", "mesh.glb", "blender-process",
                                          None, blocked_lic),
            },
            "licence": blocked_lic,
            "main_artifact": "process:mesh",
        }]
        _write_asset(self.lib, "blocked-0001", "blocked prop", versions=versions)
        report = asset_disclosure("blocked-0001", library=self.lib)
        self.assertTrue(report["summary"]["any_blocked_licence"])
        self.assertTrue(report["exported_versions"][0]["licence"]["blocked"])
        self.assertEqual(report["exported_versions"][0]["licence"]["classification"], "non-commercial")

    def test_library_disclosure_aggregates(self):
        self._exported_ai_asset()
        blender_lic = _licence("not-applicable", components=[_comp("Blender", "not-applicable", "GPL-2.0-or-later")])
        _write_asset(self.lib, "crate-0001", "crate", versions=[{
            "version": "v0001", "pipeline": "prop-3d", "status": "completed", "level": "exported",
            "exported": True, "created_at": "2026-12-18T00:00:00Z", "ended_at": "2026-12-18T00:01:00Z",
            "plan": [_stage("blender-procedural", "Blender procedural prop", "5.3.0",
                            "mesh.generate.from-procedure", marks="generated")],
            "artifacts": {
                "process:mesh": _artifact("process", "processed.glb", "mesh.glb", "blender-process",
                                          None, blender_lic),
            },
            "licence": blender_lic, "main_artifact": "process:mesh",
        }])
        report = library_disclosure(self.lib)
        self.assertEqual(report["release"]["assets"], 2)
        self.assertEqual(report["release"]["assets_with_generative_ai"], 1)
        self.assertFalse(report["release"]["assets_with_blocked_licence"])
        self.assertTrue(report["release"]["steam_ai_disclosure_required"])

    def test_markdown_report(self):
        self._exported_ai_asset()
        report = asset_disclosure("lantern-prop-076553", library=self.lib)
        md = disclosure_markdown({"release": {"assets": 1, "assets_with_generative_ai": 1,
                                              "assets_with_blocked_licence": 0,
                                              "steam_ai_disclosure_required": True},
                                  "assets": [report]})
        self.assertIn("# Steam AI-content disclosure", md)
        self.assertIn("lantern prop", md)
        self.assertIn("assetfurnace-pixal3d", md)
        self.assertIn("pixal3d-sv-q8_0-v1", md)
        self.assertIn("Show 'Built with DINOv3'", md)
        self.assertIn("Blender", md)
        self.assertIn("conditional", md)


if __name__ == "__main__":
    unittest.main()
