"""What an asset is for: details, project defaults, variations, batches and the advice they bring."""

import tempfile
import unittest
from pathlib import Path

from tools.core import batch, glb, notes, quality, validation
from tools.core.assets import Library
from tools.tests.test_core import BOX, BOX_IDX, make_glb


class MeantTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.lib = Library(self.tmp / "library")

    def test_details_and_defaults(self):
        asset = self.lib.create("Oak chair")["id"]
        self.lib.update(asset, {"tags": ["wood"], "tier": "balanced"})
        self.assertEqual(self.lib.get(asset)["tags"], ["wood"])
        with self.assertRaisesRegex(ValueError, "tier must be"):
            self.lib.update(asset, {"tier": "huge"})
        with self.assertRaisesRegex(ValueError, "cannot set"):
            self.lib.update(asset, {"versions": []})
        self.assertEqual(self.lib.defaults({"target": "web"}), {"target": "web"})
        self.assertEqual(self.lib.defaults(), {"target": "web"})

    def test_advice_never_fails_a_model(self):
        model = make_glb(self.tmp / "a.glb", BOX, BOX_IDX)
        report = validation.validate_prop_3d(model, {})
        quality.advise(report, glb.read(model), {"name": "Door", "target": "web", "tier": "lightweight"})
        found = {c.id: c for c in report.checks}
        self.assertEqual(found["mesh.tier"].status, "pass")
        self.assertEqual((found["scale.usual"].status, found["scale.usual"].severity), ("fail", "warning"))
        self.assertIn("web.compression", found)
        self.assertTrue(report.passed)

    def test_batch_creates_the_assets_and_says_where_they_stand(self):
        spec = {"title": "Tavern", "tier": "balanced", "style": "low poly",
                "items": [{"name": "Stool"}, {"name": "Mug", "method": "ai"}]}
        made = batch.create(self.lib, spec)
        self.assertEqual(made["counts"], {"to do": 2})
        self.assertEqual(made["tokens_estimate"], [100_000, 150_000])
        self.assertEqual(self.lib.get(made["items"][0]["asset_id"])["style"], "low poly")
        self.assertEqual(batch.listing(self.lib)[0]["id"], made["id"])
        with self.assertRaisesRegex(ValueError, "needs a name"):
            batch.create(self.lib, {"title": "x", "items": [{"name": "ok"}, {}]})
        self.assertEqual(len(self.lib.list()), 2)     # nothing half-made

    def test_a_variation_starts_with_its_notes(self):
        first, second = self.lib.create("a")["id"], self.lib.create("b")["id"]
        self.lib.new_version(first, "copy-3d", {})
        notes.add(self.lib, first, "v0001", "the leg is bent", "0,1,0")
        notes.seed(self.lib, second, first, "make it taller")
        self.assertEqual([n["text"] for n in notes.listing(self.lib, second)], ["make it taller", "the leg is bent"])
        self.assertEqual(notes.open_count(self.lib, second), 2)


if __name__ == "__main__":
    unittest.main()
