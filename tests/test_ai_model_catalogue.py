import json
import tempfile
import unittest
from pathlib import Path

from company_intelligence.catalogue.ai_models import (
    load_bundled_clay_use_ai_costs, load_clay_use_ai_costs,
)


class ClayAIModelCatalogueTests(unittest.TestCase):
    def test_user_observed_snapshot_preserves_all_models_and_exact_costs(self):
        catalogue = load_bundled_clay_use_ai_costs()

        self.assertEqual(catalogue.observed_at, "2026-09-16")
        self.assertEqual(catalogue.cost_unit, "credits_per_row")
        self.assertEqual(len(catalogue.options), 41)
        self.assertEqual(catalogue.require_model("Argon").credits_per_row, 3.0)
        self.assertEqual(catalogue.require_model("Luna").credits_per_row, 0.4)
        self.assertEqual(catalogue.require_model("GLM 5.3 Flash").credits_per_row, 0.2)
        self.assertEqual(catalogue.require_model("Claude Opus 5").credits_per_row, 7.0)

    def test_unknown_model_is_rejected_instead_of_fuzzy_matched(self):
        catalogue = load_bundled_clay_use_ai_costs()
        with self.assertRaisesRegex(ValueError, "Unknown Clay Use AI model"):
            catalogue.require_model("GPT-ish")

    def test_duplicate_model_names_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "costs.json"
            path.write_text(json.dumps({
                "observed_at": "2026-09-16",
                "source": "test",
                "cost_unit": "credits_per_row",
                "pricing_note": "test only",
                "options": [
                    {"model": "Same", "credits_per_row": 1},
                    {"model": "Same", "credits_per_row": 2},
                ],
            }))
            with self.assertRaisesRegex(ValueError, "Duplicate Clay Use AI models: Same"):
                load_clay_use_ai_costs(path)
