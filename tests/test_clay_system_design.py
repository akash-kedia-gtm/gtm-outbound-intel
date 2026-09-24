import json
import tempfile
import unittest
from pathlib import Path

from company_intelligence.clay_system_design import approve_system_preview, build_clay_system, preview_clay_system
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
                strategy = candidate_plan["system_design"]
                second_rule = dict(strategy["steps"]["7"]["requirement_rules"][0])
                second_rule["requirement_id"] = "r2"
                strategy["steps"]["7"]["requirement_rules"].append(second_rule)
                strategy["steps"]["9"]["questions"][0]["pathways"][0]["criteria"].append({
                    "requirement_id": "r2", "criterion": "Second testable criterion", "role": "supporting",
                })
                second_column = dict(strategy["steps"]["10"]["evidence_columns"][0])
                second_column.update(action_id="jobs-lookup-second", column_name="Second evidence",
                                     requirement_ids=["r2"])
                strategy["steps"]["10"]["evidence_columns"].append(second_column)
        portfolio_input = root / "portfolio_input.json"
        portfolio_input.write_text(json.dumps({"campaign_brief": business_brief,
                                               "campaign_steps": steps, "causal_review": causal_review(),
                                               "route_space_review": review,
                                               "execution_plans": plans}))
        reviewed = create_execution_plan_portfolio(campaign_path, portfolio_input, root / "review")
        selected_path = select_execution_plan(reviewed["portfolio_json"], "route-a", root / "selected.json",
                                              database, "Campaign owner")
        return store, campaign, campaign_path, selected_path, business_brief

    def _build(self, store, campaign_path, selected_path, root):
        preview = preview_clay_system(
            store.database_path, campaign_path, selected_path, root / "preview",
        )
        approval = approve_system_preview(
            preview["semantic_review"], "Campaign owner", root / "semantic_approval.json",
        )
        return build_clay_system(
            store.database_path, campaign_path, selected_path, approval, root / "output",
        )

    def test_builds_complete_clay_brief_without_company_frame_approval_or_credits(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store, campaign, campaign_path, selected_path, business_brief = self._setup(root)
            outputs = self._build(store, campaign_path, selected_path, root)
            report = outputs["operator_brief"].read_text()
            self.assertIn("## 6. Find Companies setup", report)
            self.assertIn("### Input mapping", report)
            self.assertIn("### Provider parameters", report)
            self.assertIn("Company Domain", report)
            self.assertIn("current company job listings", report)
            self.assertIn("## 14. Step 11 assurance loop", report)
            self.assertIn("Clay has not run", report)
            self.assertNotIn("```json", report)
            self.assertNotIn("{{", report)
            self.assertEqual(len(store.list_by(ClaySystemDesign, "campaign_id", campaign.campaign_id)), 1)
            with store._connection() as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0], 0)
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM campaign_frameworks").fetchone()[0], 0)

    def test_uncapped_owner_guidance_does_not_block_system_build(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store, campaign, campaign_path, selected_path, business_brief = self._setup(root, uncapped=True)
            outputs = self._build(store, campaign_path, selected_path, root)
            report = outputs["operator_brief"].read_text()
            self.assertIn("Worst-case pilot Data Credits: 5.0", report)
            self.assertIn("no_limit", report)

    def test_same_canonical_x_can_be_configured_as_two_distinct_actions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store, campaign, campaign_path, selected_path, business_brief = self._setup(root, multi_action=True)
            outputs = self._build(store, campaign_path, selected_path, root)
            saved = json.loads(outputs["design"].read_text())
            self.assertEqual([item["x_id"] for item in saved["steps"]["10"]["evidence_columns"]],
                             ["X-95D4EAD80A", "X-95D4EAD80A"])
            self.assertEqual(saved["workflow_status"]["stage"], "clay_system_design_validated")

if __name__ == "__main__":
    unittest.main()
