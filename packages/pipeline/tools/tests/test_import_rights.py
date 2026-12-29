"""Rights of imported files: a person's word is recorded as theirs, never as verified."""

from __future__ import annotations

import unittest

from tools.core.licensing import CLASSIFICATIONS, combine
from tools.core.pipelines import PIPELINES
from tools.core.pipelines.builtin.views import brush_stages
from tools.core.providers.importer import _declared

DECLARED = "declared by the user, not verified"


class ImportRightsTest(unittest.TestCase):
    def test_a_claim_of_being_clear_is_recorded_as_conditional(self):
        for claim in ("commercial-clear", "not-applicable"):
            summary = combine([_declared("a.glb", {"licence": claim})])
            self.assertEqual(summary["classification"], "conditional", claim)
            self.assertEqual(summary["conditions"], [DECLARED])

    def test_nothing_or_nonsense_is_unknown(self):
        for claim in (None, "", "Non-Commercial"):
            self.assertEqual(_declared("a.glb", {"licence": claim}).classification, "unknown")

    def test_restrictions_are_kept_and_flagged(self):
        for claim in ("non-commercial", "territory-restricted"):
            self.assertTrue(combine([_declared("a.glb", {"licence": claim})])["blocked"])

    def test_the_note_is_kept(self):
        for claim in CLASSIFICATIONS:
            self.assertEqual(_declared("a.glb", {"licence": claim, "licence_note": "from Ana"}).output_terms, "from Ana")

    def test_brush_masks_apollo_made_stay_not_applicable(self):
        p = {"brushes": '[{"on": "front", "mask": "m.png", "text": "a hat"}]'}
        mask = brush_stages(p, 1, "front", "reference:source")[0][0]
        self.assertEqual(_declared("m.png", mask.params).classification, "not-applicable")

    def test_every_form_that_asks_for_a_licence_takes_a_note(self):
        for pipeline in PIPELINES.values():
            names = {spec.name for spec in pipeline.params}
            if names & {"licence", "image_licence", "audio_licence"}:
                self.assertIn("licence_note", names, pipeline.id)


if __name__ == "__main__":
    unittest.main()
