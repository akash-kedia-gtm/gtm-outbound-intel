import json
import tempfile
import unittest
from pathlib import Path

from company_intelligence.plan_portfolio import create_execution_plan_portfolio, select_execution_plan
from company_intelligence.schemas import CampaignBrief, CampaignPlanSelection, CampaignSelection, CampaignVersion, ClientProfile
from company_intelligence.storage import CompanyIntelligenceStore


def brief():
    return {
        "product_offer": "Executive search",
        "target_company_context": "Growth companies",
        "objective": "Prioritize companies",
        "company_decision": "Whether to advance",
        "prediction_target": "Leadership-search need",
        "target_company_filters": [{"field": "Location", "operator": "is", "value": "India", "reason": "Market"}],
        "target_designations": ["Founder", "CEO"],
        "evidence_requirements": [{"requirement": "Fresh senior openings"}],
        "freshness_rules": {"minimum_days_since_posted": 0, "maximum_days_since_posted": 14},
        "qualification_rules": ["Two distinct senior functions"],
        "rejection_rules": ["No fresh senior role"],
        "review_rules": ["Ambiguous title"],
        "downstream_intent": ["Support later buyer selection"],
        "volume_and_budget": {"pilot_rows": 10, "maximum_credits_per_row": 4,
                              "maximum_data_credits": 40, "maximum_clay_actions": 40},
        "quality_assurance": ["Review every pilot row"],
    }


def plan(plan_id, mode="formula", cost=0):
    step = {
        "mode": mode, "purpose": "Classify supplied jobs", "run_condition": "Jobs is not empty",
        "credits_per_processed_row": cost,
    }
    if mode == "formula":
        step["deterministic_rule"] = "Count distinct mapped functions"
    else:
        step["why_formula_is_insufficient"] = "Ambiguous titles require semantic interpretation"
        step["model"] = "Helium"
    return {
        "plan_id": plan_id, "name": plan_id, "summary": "Complete option", "approach": "Native job search",
        "evidence_steps": [{"x_id": "X-95D4EAD80A", "purpose": "Find active jobs", "run_when": "Every candidate"}],
        "decision_steps": [step], "expected_coverage": "Structured current jobs",
        "strengths": ["Low cost"], "limitations": ["Source coverage"], "risks": ["Missing data"],
        "qa_steps": ["Test ten rows"], "stop_rules": ["Stop on source error"], "pilot_rows": 10,
        "clay_actions_per_row": 2, "action_estimate_basis": "One job lookup and one conditional classification action",
    }


def campaign_steps(campaign, campaign_brief):
    return {
        "0": {"campaign_id": campaign.campaign_id, "selection_reason": "Owner chose this bounded campaign"},
        "1": {"offer": campaign_brief["product_offer"],
              "target_context": campaign_brief["target_company_context"],
              "objective": campaign_brief["objective"],
              "company_decision": campaign_brief["company_decision"],
              "prediction": campaign_brief["prediction_target"],
              "exclusions_note": "Company intelligence only"},
        "2": {"customer_outcome": "Reduce time spent finding leadership talent",
              "why_the_offer_creates_it": "Specialist search expands candidate coverage"},
        "3": {"conditions": [{"id": "c1", "condition": "A consequential search is needed",
                              "why_value_depends_on_it": "Routine roles do not warrant specialist search"}]},
        "4": {"observables": [{"id": "o1", "condition_id": "c1", "measure": "Active leadership vacancy",
                               "limitations": "A job title alone does not prove difficulty"}]},
        "5": {"requirements": [{"id": "r1", "observable_id": "o1", "fact_needed": "Current role listing",
                                "scope": "Company", "freshness": "Current", "supports": "Active role",
                                "challenges": "Ambiguous date", "rules_out": "Closed role"}]},
    }


class PlanPortfolioTests(unittest.TestCase):
    def test_plan_comparison_requires_complete_causal_steps_and_action_ceiling(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign = CampaignVersion("Campaign", "Hypothesis", "v1", selection_id="selected")
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            steps = campaign_steps(campaign, brief())
            del steps["5"]
            input_path = root / "input.json"
            input_path.write_text(json.dumps({"campaign_brief": brief(), "campaign_steps": steps,
                                              "execution_plans": [plan("a"), plan("b")]}))
            with self.assertRaisesRegex(ValueError, "campaign Steps 0–5"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")
            budgetless = brief()
            del budgetless["volume_and_budget"]["maximum_clay_actions"]
            input_path.write_text(json.dumps({"campaign_brief": budgetless,
                                              "campaign_steps": campaign_steps(campaign, brief()),
                                              "execution_plans": [plan("a"), plan("b")]}))
            with self.assertRaisesRegex(ValueError, "maximum Clay Actions"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")

    def test_complete_portfolio_requires_human_selection(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign_path = root / "campaign.json"
            store = CompanyIntelligenceStore(root / "strategy.sqlite")
            client = store.save(ClientProfile("Test seller", "https://seller.example", "Executive search"))
            human_selection = store.save(CampaignSelection(client.client_id, [{"name": "Campaign"}],
                                                           selected_campaign_name="Campaign", status="selected"))
            campaign = store.save(CampaignVersion("Campaign", "Hypothesis", "v1", client_id=client.client_id,
                                                  selection_id=human_selection.selection_id))
            campaign_brief = brief()
            store.save(CampaignBrief(campaign.campaign_id, campaign_brief["product_offer"],
                                     campaign_brief["target_company_context"], campaign_brief["objective"],
                                     campaign_brief["company_decision"], campaign_brief["prediction_target"]))
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            input_path = root / "input.json"
            input_path.write_text(json.dumps({
                "campaign_brief": brief(),
                "campaign_steps": campaign_steps(campaign, campaign_brief),
                "execution_plans": [plan("formula-first"), plan("semantic-ai", "ai", 1)],
            }))
            outputs = create_execution_plan_portfolio(campaign_path, input_path, root / "review")
            portfolio = json.loads(outputs["portfolio_json"].read_text())
            self.assertEqual(portfolio["selection"]["status"], "pending_human_selection")
            self.assertEqual(portfolio["execution_plans"][0]["cost_model"]["scenario_credits"]["1000"], 500)
            self.assertEqual(portfolio["execution_plans"][1]["cost_model"]["scenario_credits"]["1000"], 1500)
            self.assertIn("Eventual target designations", outputs["brief"].read_text())

            selected = select_execution_plan(outputs["portfolio_json"], "formula-first", root / "selected.json",
                                             store.database_path, "Test CEO")
            selected_data = json.loads(selected.read_text())
            self.assertEqual(selected_data["plan_selection"]["status"], "selected")
            saved = store.get(CampaignPlanSelection, selected_data["plan_selection_id"])
            self.assertEqual(saved.selected_plan_id, "formula-first")
            with self.assertRaisesRegex(ValueError, "already has a selected plan"):
                select_execution_plan(outputs["portfolio_json"], "semantic-ai", root / "other.json",
                                      store.database_path, "Test CEO")

    def test_ai_must_explain_why_formula_is_insufficient(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign_path = root / "campaign.json"
            campaign = CampaignVersion("Campaign", "Hypothesis", "v1", selection_id="selected")
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            bad = plan("bad", "ai", 1)
            del bad["decision_steps"][0]["why_formula_is_insufficient"]
            input_path = root / "input.json"
            input_path.write_text(json.dumps({"campaign_brief": brief(), "campaign_steps": campaign_steps(campaign, brief()),
                                              "execution_plans": [bad, plan("good")]}))
            with self.assertRaisesRegex(ValueError, "formula is insufficient"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")

    def test_brief_requires_target_designations_and_freshness(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign_path = root / "campaign.json"
            campaign = CampaignVersion("Campaign", "Hypothesis", "v1", selection_id="selected")
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            incomplete = brief()
            incomplete["target_designations"] = []
            input_path = root / "input.json"
            input_path.write_text(json.dumps({"campaign_brief": incomplete, "campaign_steps": campaign_steps(campaign, brief()),
                                              "execution_plans": [plan("a"), plan("b")]}))
            with self.assertRaisesRegex(ValueError, "target_designations"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")

    def test_open_ended_45_day_campaign_is_allowed_without_invented_upper_bound(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign_path = root / "campaign.json"
            campaign = CampaignVersion("Persistent vacancy", "Hypothesis", "v1", selection_id="selected")
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            campaign_brief = brief()
            campaign_brief["freshness_rules"] = {"minimum_days_since_posted": 45,
                                                   "maximum_days_since_posted": None}
            input_path = root / "input.json"
            input_path.write_text(json.dumps({"campaign_brief": campaign_brief,
                                              "campaign_steps": campaign_steps(campaign, campaign_brief),
                                              "execution_plans": [plan("formula-first"), plan("conditional-ai", "ai", 1)]}))
            outputs = create_execution_plan_portfolio(campaign_path, input_path, root / "review")
            self.assertIn("45+ days since posted (no upper limit)", outputs["brief"].read_text())
            self.assertIsNone(json.loads(outputs["brief_json"].read_text())["freshness_rules"]["maximum_days_since_posted"])
