import json
import tempfile
import unittest
from pathlib import Path

from company_intelligence.discovery import (
    _create_legacy_discovery_plan_for_regression_tests as create_company_discovery_plan,
)
from company_intelligence.discovery import create_company_discovery_plan as retired_discovery_plan
from company_intelligence.schemas import CampaignVersion


def plan_payload():
    return {
        "source_filters": [
            {"field": "Location", "operator": "includes", "value": "India", "reason": "Service market"},
            {"field": "Employee count", "operator": "is between", "value": "25–1000", "reason": "Growth band"},
        ],
        "classification_rules": ["Group senior openings by business function."],
        "classification_automation": {
            "tool": "Clay Use AI",
            "use_case": "Create or modify content",
            "input_column": "Job Openings",
            "input_requirement": "A structured list containing job titles; a count alone is insufficient.",
            "column_reference": "{{Job Openings}}",
            "preprocessing_steps": ["Expose the full job records.", "Create a 0–14-day freshness gate."],
            "run_condition": "Job Openings is not empty AND AI Qualification is empty",
            "prompt": "Classify only this supplied data. Do not browse. Data: {{Job Openings}}",
            "output_schema": {
                "type": "object",
                "properties": {
                    "senior_roles_found": {"type": "array"},
                    "distinct_functions": {"type": "array"},
                    "distinct_function_count": {"type": "integer"},
                    "decision": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": [
                    "senior_roles_found", "distinct_functions", "distinct_function_count", "decision", "reason",
                ],
            },
            "human_review_rule": "Review all pilot rows; later review only REVIEW decisions and a sample.",
            "model_selection": "Current Clay model; capture exact name before scaling",
            "observed_credits_per_row": 3,
            "cost_note": "Confirm the selected model's preview before running.",
        },
        "evidence_steps": [
            {"x_id": "X-E1A96F2F37", "purpose": "Collect openings", "run_when": "Every pilot row"},
        ],
        "advance_condition": "At least two senior functions show credible hiring need.",
        "reject_conditions": ["Only one isolated opening exists."],
        "pilot_company_count": 10,
        "per_company_credit_cap": 2,
    }


class CompanyDiscoveryTests(unittest.TestCase):
    def test_public_discovery_bypass_is_retired(self):
        with self.assertRaisesRegex(ValueError, "retired"):
            retired_discovery_plan("campaign.json", "plan.json", "output")

    def test_plan_starts_without_a_prospect_and_resolves_exact_x_ids(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(CampaignVersion(
                name="Multi-function leadership scale-up", hypothesis="Several functions are scaling",
                version="v1",
            ).to_dict()))
            input_path = root / "plan.json"
            input_path.write_text(json.dumps(plan_payload()))

            outputs = create_company_discovery_plan(campaign_path, input_path, root / "output")
            normalized = json.loads(outputs["json"].read_text())
            operator_plan = outputs["operator_plan"].read_text()

            self.assertFalse(normalized["source_is_catalogue_x"])
            self.assertNotIn("company_id", normalized)
            self.assertEqual(normalized["evidence_steps"][0]["canonical_name"], "Company Job Openings")
            self.assertEqual(normalized["worst_case_cost_per_company"], 2.0)
            self.assertIn("Clay Find Companies", operator_plan)
            self.assertIn("Do not find people", operator_plan)
            self.assertIn("Copy-paste prompt", operator_plan)
            self.assertIn("{{Job Openings}}", operator_plan)
            self.assertEqual(normalized["classification_automation"]["tool"], "Clay Use AI")
            self.assertEqual(normalized["combined_cost_per_ai_processed_company"], 5.0)
            self.assertEqual(normalized["maximum_combined_cost_for_full_pilot"], 50.0)
            self.assertIn("0–14-day freshness gate", operator_plan)

    def test_unknown_x_id_is_rejected_instead_of_name_matching(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(CampaignVersion(
                name="Campaign", hypothesis="Hypothesis", version="v1",
            ).to_dict()))
            payload = plan_payload()
            payload["evidence_steps"][0]["x_id"] = "similar-sounding-name"
            input_path = root / "plan.json"
            input_path.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError, "Unknown canonical X_ID"):
                create_company_discovery_plan(campaign_path, input_path, root / "output")

    def test_ai_recommendation_without_executable_prompt_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(CampaignVersion(
                name="Campaign", hypothesis="Hypothesis", version="v1",
            ).to_dict()))
            payload = plan_payload()
            del payload["classification_automation"]["prompt"]
            input_path = root / "plan.json"
            input_path.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError, "Classification automation is missing: prompt"):
                create_company_discovery_plan(campaign_path, input_path, root / "output")

    def test_classification_rejects_claygent_use_case(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(CampaignVersion(
                name="Campaign", hypothesis="Hypothesis", version="v1",
            ).to_dict()))
            payload = plan_payload()
            payload["classification_automation"]["use_case"] = "Web research (Claygent)"
            input_path = root / "plan.json"
            input_path.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError, "Create or modify content"):
                create_company_discovery_plan(campaign_path, input_path, root / "output")

    def test_negative_observed_ai_cost_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(CampaignVersion(
                name="Campaign", hypothesis="Hypothesis", version="v1",
            ).to_dict()))
            payload = plan_payload()
            payload["classification_automation"]["observed_credits_per_row"] = -1
            input_path = root / "plan.json"
            input_path.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError, "credits cannot be negative"):
                create_company_discovery_plan(campaign_path, input_path, root / "output")

    def test_credit_cap_is_enforced_before_operator_plan_is_created(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(CampaignVersion(
                name="Campaign", hypothesis="Hypothesis", version="v1",
            ).to_dict()))
            payload = plan_payload()
            payload["per_company_credit_cap"] = 1
            input_path = root / "plan.json"
            input_path.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError, "above the 1.00 credit cap"):
                create_company_discovery_plan(campaign_path, input_path, root / "output")

    def test_per_result_billing_cannot_masquerade_as_a_company_cap(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(CampaignVersion(
                name="Campaign", hypothesis="Hypothesis", version="v1",
            ).to_dict()))
            payload = plan_payload()
            payload["evidence_steps"] = [{
                "x_id": "X-489CC4A8B5", "purpose": "Department growth", "run_when": "Every row",
            }]
            payload["per_company_credit_cap"] = 8
            input_path = root / "plan.json"
            input_path.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError, "fixed per-company pilot cap cannot be guaranteed"):
                create_company_discovery_plan(campaign_path, input_path, root / "output")

    def test_capability_scoped_to_both_can_support_company_discovery(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(CampaignVersion(
                name="Campaign", hypothesis="Hypothesis", version="v1",
            ).to_dict()))
            payload = plan_payload()
            payload["evidence_steps"] = [{
                "x_id": "X-95D4EAD80A", "purpose": "Find active jobs", "run_when": "Every row",
            }]
            payload["per_company_credit_cap"] = 0.5
            input_path = root / "plan.json"
            input_path.write_text(json.dumps(payload))

            outputs = create_company_discovery_plan(campaign_path, input_path, root / "output")
            normalized = json.loads(outputs["json"].read_text())

            self.assertEqual(normalized["evidence_steps"][0]["canonical_name"], "Find Active Job Openings — Clay")
            self.assertEqual(normalized["worst_case_cost_per_company"], 0.5)
