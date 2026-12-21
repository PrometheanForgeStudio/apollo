"""Regression set: pinned provider/pipeline runs that assert output level and
validation on each change. Real tools only — Blender and Godot must be
installed, otherwise the whole module is skipped. Each case runs in its own
temp library so nothing lands in the game's folder.

A regression here means a completed run stops validating, drops below the
expected level, or stops producing its exports. Wall time is recorded to
``regression_baseline.json`` as a trend signal; an absolute ceiling per case
catches a total break or hang without being flaky on minor variance.
"""

from __future__ import annotations

import json
import tempfile
import time
import unittest
from pathlib import Path

from tools.core.assets import Library
from tools.core.pipeline import run
from tools.core.pipelines import get
from tools.tests.test_core import run_to_completion
from tools.core.providers import default_registry
from tools.core.storage import slug
from tools.core import storage

BLENDER = default_registry().get("blender-procedural").detect().installed
GODOT = default_registry().get("godot-import").detect().installed

BASELINE_FILE = Path(__file__).with_suffix(".baseline.json")


def _load_baseline() -> dict:
    try:
        return json.loads(BASELINE_FILE.read_text())
    except Exception:
        return {}


def _save_baseline(data: dict) -> None:
    try:
        BASELINE_FILE.write_text(json.dumps(data, indent=2) + "\n")
    except Exception:
        pass


def _assert_exported(lib: Library, asset_id: str, version: str, rec: dict,
                     asset_name: str) -> None:
    pkg_name = slug(asset_name)
    self_msg = f"{asset_name}: {rec.get('error')}"
    assert rec["status"] == "completed", self_msg
    assert rec["validation"]["passed"], f"{asset_name}: validation failed: {rec['validation']['report']}"
    assert rec["level"] == "exported", f"{asset_name}: level {rec['level']!r}, expected exported"
    pkg = lib.asset_dir(asset_id) / "exports" / "godot" / version / pkg_name
    assert (pkg / f"{pkg_name}.glb").exists(), f"{asset_name}: package GLB missing"
    assert (pkg / "LICENSES.md").exists(), f"{asset_name}: LICENSES.md missing"
    manifest = json.loads((pkg / f"{pkg_name}.asset-manifest.json").read_text())
    main = rec["main_artifact"]
    assert manifest["artifacts"][main]["sha256"] == storage.sha256(pkg / f"{pkg_name}.glb"), \
        f"{asset_name}: manifest sha mismatch"


def _time_ceiling(seconds: float) -> float:
    """Generous absolute ceiling: catches a hang/break, not minor variance."""
    return seconds


@unittest.skipUnless(BLENDER and GODOT, "Blender and Godot not installed")
class RegressionProp3dTest(unittest.TestCase):
    """Pinned prop-3d runs: crate and barrel, procedural source, exported."""

    def setUp(self):
        self.lib = Library(Path(tempfile.mkdtemp()))
        self.baseline = _load_baseline()

    def tearDown(self):
        _save_baseline(self.baseline)

    def _run_recipe(self, recipe: str, name: str, ceiling: float):
        asset = self.lib.create(f"Regress {recipe}")
        params = {"source": "procedural", "recipe": recipe, "seed": 1,
                  "target_height_m": "1.0", "max_triangles": "5000", "name": name}
        version = self.lib.new_version(asset["id"], "prop-3d", params)
        start = time.monotonic()
        rec = run_to_completion(self.lib, asset["id"], version["version"], get("prop-3d"),
                                default_registry(), log=lambda m: None)
        elapsed = time.monotonic() - start
        key = f"prop-3d/{recipe}"
        prev = self.baseline.get(key, {}).get("seconds")
        self.baseline[key] = {"seconds": round(elapsed, 2), "prev": prev}
        if prev is not None and elapsed > 2 * prev:
            print(f"\n[regression-timing] {key}: {elapsed:.2f}s (baseline {prev:.2f}s) — slower than 2x")
        self.assertLessEqual(elapsed, ceiling,
                             f"{recipe}: {elapsed:.2f}s exceeds ceiling {ceiling}s")
        return asset["id"], version["version"], rec, asset["name"]

    def test_crate_exported(self):
        aid, vid, rec, aname = self._run_recipe("crate", "test-crate", _time_ceiling(60))
        _assert_exported(self.lib, aid, vid, rec, aname)
        assert rec["licence"]["classification"] == "not-applicable", rec["licence"]

    def test_barrel_exported(self):
        aid, vid, rec, aname = self._run_recipe("barrel", "test-barrel", _time_ceiling(60))
        _assert_exported(self.lib, aid, vid, rec, aname)


if __name__ == "__main__":
    unittest.main()
