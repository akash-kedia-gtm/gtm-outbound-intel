import copy
import json
import tempfile
import unittest
from pathlib import Path

from company_intelligence.governance import create_run_manifest, validate_run_manifest
from company_intelligence.plan_portfolio import create_execution_plan_portfolio
from company_intelligence.schemas import CampaignVersion
from company_intelligence.strategy_design import validate_pre_execution_strategy
from test_plan_portfolio import brief, campaign_steps, causal_review, plan, route_space


class RetrospectiveGovernanceTests(unittest.TestCase):
    def test_run_manifest_prevents_hidden_campaign_carryover(self):
        with self.assertRaisesRegex(ValueError, "fresh run cannot inherit"):
            validate_run_manifest({
                "mode": "fresh", "client_workspace": "/client", "repository_revision": "sha",
                "declared_by": "Owner", "source_campaign": {"campaign_id": "old"},
            })
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "manifest.json"
            source.write_text(json.dumps({
                "mode": "audit_only", "client_workspace": "/client", "repository_revision": "sha",
                "declared_by": "Owner", "source_campaign": None,
            }))
            target = create_run_manifest(source, root / "run_manifest.json")
            self.assertEqual(json.loads(target.read_text())["mode"], "audit_only")

    def _write(self, root, review, plans=None):
        campaign = CampaignVersion("Campaign", "Hypothesis", "v1", selection_id="selected")
        campaign_path = root / "campaign.json"
        campaign_path.write_text(json.dumps(campaign.to_dict()))
        input_path = root / "input.json"
        input_path.write_text(json.dumps({
            "campaign_brief": brief(), "campaign_steps": campaign_steps(campaign, brief()),
            "causal_review": causal_review(), "route_space_review": review,
            "execution_plans": plans or [plan("route-a"), plan("route-b")],
        }))
        return campaign_path, input_path

    def test_fifteen_pathways_are_required_before_composition(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            review = route_space("route-a", "route-b")
            review["pathway_candidates"] = review["pathway_candidates"][:14]
            campaign_path, input_path = self._write(root, review)
            with self.assertRaisesRegex(ValueError, "at least 15"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")

    def test_generic_operational_setup_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plans = [plan("route-a"), plan("route-b")]
            plans[0]["system_design"]["steps"]["6"]["find_companies"]["filters"][0]["value"] = "Target geography"
            campaign_path, input_path = self._write(root, route_space("route-a", "route-b"), plans)
            with self.assertRaisesRegex(ValueError, "generic placeholder"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")

    def test_generic_provider_parameter_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plans = [plan("route-a"), plan("route-b")]
            plans[0]["system_design"]["steps"]["10"]["evidence_columns"][0][
                "operational_spec"
            ]["provider_parameters"]["record_type"] = "TBD"
            campaign_path, input_path = self._write(root, route_space("route-a", "route-b"), plans)
            with self.assertRaisesRegex(ValueError, "generic placeholder"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")

    def test_composition_savings_math_is_recalculated_and_bad_input_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            review = route_space("route-a", "route-b")
            review["composition_review"]["composites"][0]["credit_savings_percent"] = 99.9
            campaign_path, input_path = self._write(root, review)
            with self.assertRaisesRegex(ValueError, "credit-savings math"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")

    def test_lifecycle_stale_assumption_cannot_pass_selected_stage(self):
        campaign = CampaignVersion("Campaign", "Hypothesis", "v1", selection_id="selected")
        candidate = plan("route-a")
        candidate["cost_model"] = {"worst_case_pilot_credits": 5, "worst_case_pilot_actions": 20}
        candidate["system_design"]["pre_execution_assumptions"].append(
            "The exact query will be frozen after selection is complete."
        )
        with self.assertRaisesRegex(ValueError, "Lifecycle-stale"):
            validate_pre_execution_strategy(
                campaign_steps(campaign, brief()), brief(), candidate, candidate["system_design"],
                lifecycle="selected",
            )


if __name__ == "__main__":
    unittest.main()
