import json
import tempfile
import unittest
from pathlib import Path

from company_intelligence.discovery import create_company_discovery_plan
from company_intelligence.schemas import CampaignVersion


def plan_payload():
    return {
        "source_filters": [
            {"field": "Location", "operator": "includes", "value": "India", "reason": "Service market"},
            {"field": "Employee count", "operator": "is between", "value": "25–1000", "reason": "Growth band"},
        ],
        "classification_rules": ["Group senior openings by business function."],
        "evidence_steps": [
            {"x_id": "X-E1A96F2F37", "purpose": "Collect openings", "run_when": "Every pilot row"},
        ],
        "advance_condition": "At least two senior functions show credible hiring need.",
        "reject_conditions": ["Only one isolated opening exists."],
        "pilot_company_count": 10,
        "per_company_credit_cap": 2,
    }


class CompanyDiscoveryTests(unittest.TestCase):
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
