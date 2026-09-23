import json
import tempfile
import unittest
from pathlib import Path

from company_intelligence.clay_system_design import build_clay_system
from company_intelligence.plan_portfolio import create_execution_plan_portfolio, select_execution_plan
from company_intelligence.schemas import CampaignBrief, CampaignSelection, CampaignVersion, ClaySystemDesign, ClientProfile
from company_intelligence.storage import CompanyIntelligenceStore
from test_plan_portfolio import brief, campaign_steps, causal_review, plan, route_space


class ClaySystemDesignTests(unittest.TestCase):
    def _setup(self, root, uncapped=False, multi_action=False):
        database = root / "strategy.sqlite"
        store = CompanyIntelligenceStore(database)
        client = store.save(ClientProfile("Example seller", "https://seller.example", "Research tool"))
        selection = store.save(CampaignSelection(client.client_id, [{"name": "Research workload"}],
                                                 selected_campaign_name="Research workload", status="selected"))
        campaign = store.save(CampaignVersion("Research workload", "Reduce research effort", "v1",
                                              client_id=client.client_id, selection_id=selection.selection_id))
        campaign_path = root / "campaign.json"
        campaign_path.write_text(json.dumps(campaign.to_dict()))
        business_brief = brief()
        business_brief["freshness_rules"] = {"research_activity": "Current quarter"}
        if uncapped:
            business_brief["volume_and_budget"].update({
                "maximum_credits_per_row": "no_limit", "maximum_data_credits": "no_limit",
                "maximum_clay_actions": "no_limit",
            })
        store.save(CampaignBrief(campaign.campaign_id, business_brief["product_offer"],
                                 business_brief["target_company_context"], business_brief["objective"],
                                 business_brief["company_decision"], business_brief["prediction_target"]))
        steps = campaign_steps(campaign, business_brief)
        plans = [plan("route-a"), plan("route-b")]
        review = route_space("route-a", "route-b")
        if multi_action:
            business_brief["evidence_requirements"].append({
                "id": "r2", "requirement": "A second current role fact with employer and posting date",
            })
            steps["5"]["requirements"].append({
                **steps["5"]["requirements"][0], "id": "r2",
                "fact_needed": "A second current role fact with employer and posting date",
            })
            for candidate in review["candidates"]:
                candidate["requirement_ids"] = ["r1", "r2"]
            for row in review["catalogue_audit"]["assessments"]:
                if row["x_id"] == "X-95D4EAD80A":
                    row["requirement_ids"] = ["r1", "r2"]
            for candidate_plan in plans:
                second = dict(candidate_plan["evidence_steps"][0])
                second.update(action_id="jobs-lookup-second", requirement_ids=["r2"])
                candidate_plan["evidence_steps"].append(second)
        portfolio_input = root / "portfolio_input.json"
        portfolio_input.write_text(json.dumps({"campaign_brief": business_brief,
                                               "campaign_steps": steps, "causal_review": causal_review(),
                                               "route_space_review": review,
                                               "execution_plans": plans}))
        reviewed = create_execution_plan_portfolio(campaign_path, portfolio_input, root / "review")
        selected_path = select_execution_plan(reviewed["portfolio_json"], "route-a", root / "selected.json",
                                              database, "Campaign owner")
        return store, campaign, campaign_path, selected_path, business_brief

    def _design(self, campaign, business_brief):
        design = json.loads((Path(__file__).resolve().parents[1] / "data/templates/clay_system_design.json").read_text())
        design["campaign_id"] = campaign.campaign_id
        design["selected_plan_id"] = "route-a"
        design["steps"]["0"]["campaign_id"] = campaign.campaign_id
        step1 = design["steps"]["1"]
        for target, source in (("offer", "product_offer"), ("target_context", "target_company_context"),
                               ("objective", "objective"), ("company_decision", "company_decision"),
                               ("prediction", "prediction_target")):
            step1[target] = business_brief[source]
        design["steps"]["10"]["evidence_columns"][0]["x_id"] = "X-95D4EAD80A"
        design["steps"]["10"]["evidence_columns"][0]["action_id"] = "jobs-lookup"
        for number, step in campaign_steps(campaign, business_brief).items():
            design["steps"][number] = step
        design["steps"]["7"]["requirement_rules"][0]["requirement_id"] = "r1"
        design["steps"]["9"]["questions"][0]["pathways"][0]["criteria"][0]["requirement_id"] = "r1"
        design["steps"]["10"]["evidence_columns"][0]["requirement_ids"] = ["r1"]
        return design

    def test_builds_complete_clay_brief_without_company_frame_approval_or_credits(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store, campaign, campaign_path, selected_path, business_brief = self._setup(root)
            design = self._design(campaign, business_brief)
            input_path = root / "design_input.json"
            input_path.write_text(json.dumps(design))
            outputs = build_clay_system(store.database_path, campaign_path, selected_path, input_path, root / "output")
            report = outputs["operator_brief"].read_text()
            self.assertIn("Step 6 — Find Companies", report)
            self.assertIn("Step 11 — Assurance loop", report)
            self.assertIn("no Clay rows, results, or assurance decision exist", report)
            self.assertEqual(len(store.list_by(ClaySystemDesign, "campaign_id", campaign.campaign_id)), 1)
            with store._connection() as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0], 0)
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM campaign_frameworks").fetchone()[0], 0)

    def test_uncapped_owner_guidance_does_not_block_system_build(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store, campaign, campaign_path, selected_path, business_brief = self._setup(root, uncapped=True)
            input_path = root / "design_input.json"
            input_path.write_text(json.dumps(self._design(campaign, business_brief)))
            outputs = build_clay_system(store.database_path, campaign_path, selected_path, input_path, root / "output")
            report = outputs["operator_brief"].read_text()
            self.assertIn("5.0 Data Credits", report)
            self.assertIn("no_limit", report)

    def test_same_canonical_x_can_be_configured_as_two_distinct_actions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store, campaign, campaign_path, selected_path, business_brief = self._setup(root, multi_action=True)
            design = self._design(campaign, business_brief)
            selected = json.loads(selected_path.read_text())
            design["steps"]["5"] = selected["campaign_steps"]["5"]
            second_rule = dict(design["steps"]["7"]["requirement_rules"][0])
            second_rule["requirement_id"] = "r2"
            design["steps"]["7"]["requirement_rules"].append(second_rule)
            design["steps"]["9"]["questions"][0]["pathways"][0]["criteria"].append({
                "requirement_id": "r2", "criterion": "Second testable criterion", "role": "supporting",
            })
            second_column = dict(design["steps"]["10"]["evidence_columns"][0])
            second_column.update(action_id="jobs-lookup-second", column_name="Second evidence",
                                 requirement_ids=["r2"])
            design["steps"]["10"]["evidence_columns"].append(second_column)
            input_path = root / "design_input.json"
            input_path.write_text(json.dumps(design))
            outputs = build_clay_system(store.database_path, campaign_path, selected_path, input_path, root / "output")
            saved = json.loads(outputs["design"].read_text())
            self.assertEqual([item["x_id"] for item in saved["steps"]["10"]["evidence_columns"]],
                             ["X-95D4EAD80A", "X-95D4EAD80A"])
            self.assertEqual(saved["workflow_status"]["stage"], "clay_system_design_validated")

    def test_rejects_missing_assurance_branch_and_unselected_x(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store, campaign, campaign_path, selected_path, business_brief = self._setup(root)
            design = self._design(campaign, business_brief)
            input_path = root / "design_input.json"
            design["steps"]["10"]["evidence_columns"][0]["x_id"] = "X-NOT-SELECTED"
            input_path.write_text(json.dumps(design))
            with self.assertRaisesRegex(ValueError, "selected canonical X"):
                build_clay_system(store.database_path, campaign_path, selected_path, input_path, root / "output")
            design = self._design(campaign, business_brief)
            del design["assurance_loop"]["add_y"]
            input_path.write_text(json.dumps(design))
            with self.assertRaisesRegex(ValueError, "add_y"):
                build_clay_system(store.database_path, campaign_path, selected_path, input_path, root / "output")


if __name__ == "__main__":
    unittest.main()
