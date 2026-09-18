import json
import tempfile
import unittest
from pathlib import Path

from company_intelligence.framework_workflow import (
    create_framework_review, create_operator_plan, review_case,
)
from company_intelligence.schemas import CampaignVersion
from company_intelligence.schemas import CampaignBrief, CampaignSelection, ClientProfile
from company_intelligence.schemas import CampaignPlanSelection
from company_intelligence.campaign_framework import approve_campaign_frame, start_company_case_file
from company_intelligence.plan_portfolio import _selection_digest
from company_intelligence.storage import CompanyIntelligenceStore


def example():
    campaign = CampaignVersion("Chosen campaign", "Hypothesis", "v1", selection_id="human-selection").to_dict()
    selected = {
        "campaign_id": campaign["campaign_id"],
        "plan_selection_id": "plan-selection-one",
        "plan_selection": {"status": "selected", "selected_plan_id": "p1"},
        "campaign_brief": {
            "product_offer": "Search service", "target_company_context": "Growth firm",
            "objective": "Prioritize fit", "company_decision": "Advance or not",
            "prediction_target": "Leadership need",
            "volume_and_budget": {"maximum_credits_per_row": 1},
        },
        "selected_plan": {
            "plan_id": "p1", "evidence_steps": [{"x_id": "X-95D4EAD80A"}],
        },
    }
    case = {
        "case_id": "case-one", "company_name": "Prospect Ltd",
        "steps": {
            "0": {"campaign_id": campaign["campaign_id"], "selection_reason": "Chosen by CEO"},
            "1": {"offer": "Search service", "target_context": "Growth firm", "objective": "Prioritize fit",
                  "company_decision": "Advance or not", "prediction": "Leadership need",
                  "exclusions_note": "Staffing firms excluded"},
            "2": {"customer_outcome": "Fill critical leadership gaps", "why_the_offer_creates_it": "Shortens search"},
            "3": {"conditions": [{"id": "c1", "condition": "Leadership capacity needed",
                                  "why_value_depends_on_it": "Otherwise no hiring need"}]},
            "4": {"observables": [{"id": "o1", "condition_id": "c1", "measure": "Current senior jobs",
                                   "limitations": "Posting may be stale or replacement"}]},
            "5": {"requirements": [{"id": "r1", "observable_id": "o1", "fact_needed": "Current senior posting",
                                      "scope": "Company", "freshness": "0-14 days", "supports": "Active need",
                                      "challenges": "No current listing", "rules_out": "Confirmed closed role"}]},
            "6": {"search_methods": "Read supplied company profile", "facts": [],
                  "no_facts_reason": "No sourced facts supplied yet"},
            "7": {"coverage": [{"requirement_id": "r1", "status": "unknown", "reason": "No source",
                                "fact_ids": []}]},
            "8": {"company_name": "Prospect Ltd", "domain": "prospect.example", "source": "Validated source",
                  "checked_at": "2026-09-18", "verified_by": "Analyst",
                  "identity_reason": "Domain and entity match", "status": "verified",
                  "active_domain": True, "operating_company": True, "correct_entity": True,
                  "not_duplicate": True},
            "9": {"questions": [{"id": "y1", "question": "Is leadership hiring active?",
                                "why_it_matters": "Indicates need", "pathways": [{"id": "path1",
                                "name": "Current openings", "reason": "Direct signal", "criteria": [
                                    {"requirement_id": "r1", "criterion": "Recent senior job", "role": "supporting"}]}]}]},
            "10": {"status": "planned", "selected_plan_id": "p1", "evidence_steps": [
                {"x_id": "X-95D4EAD80A", "requirement_ids": ["r1"],
                 "why_needed": "Answer open hiring question", "run_when": "Only after approval"}]},
        },
    }
    return case, campaign, selected


def bound_example(root, case, campaign):
    database = root / "run.sqlite"
    store = CompanyIntelligenceStore(database)
    campaign_record = CampaignVersion.from_dict(campaign)
    campaign_record.client_id = "client-one"
    store.save(ClientProfile("Synthetic Seller", "https://seller.example", "Search" , client_id="client-one"))
    store.save(CampaignSelection("client-one", [{"name": campaign_record.name}],
                                 selection_id=campaign_record.selection_id,
                                 selected_campaign_name=campaign_record.name, status="selected"))
    store.save(campaign_record)
    first = case["steps"]["1"]
    store.save(CampaignBrief(campaign_record.campaign_id, first["offer"], first["target_context"],
                             first["objective"], first["company_decision"], first["prediction"]))
    selected_export = example()[2]
    selected_export["campaign_id"] = campaign_record.campaign_id
    selected_export.pop("plan_selection_id")
    plan_selection = store.save(CampaignPlanSelection(
        campaign_record.campaign_id, campaign_record.version, "p1", selected_export,
        _selection_digest(selected_export), "Synthetic test selector",
        plan_selection_id="plan-selection-one",
    ))
    frame = approve_campaign_frame(store, campaign_record.campaign_id,
                                   {str(i): case["steps"][str(i)] for i in range(6)}, "Test reviewer")
    case_path = start_company_case_file(database, campaign_record.campaign_id, frame.framework_id,
                                        plan_selection.plan_selection_id,
                                        case["company_name"], "https://prospect.example", 1, root / "case.json")
    started = json.loads(case_path.read_text())
    started["steps"].update({key: value for key, value in case["steps"].items() if int(key) > 5})
    case_path.write_text(json.dumps(started))
    return database, case_path


class FrameworkWorkflowTests(unittest.TestCase):
    def test_complete_predecessors_unlock_operator_plan_but_not_credit_execution(self):
        case, campaign, selected = example()
        review = review_case(case, campaign, selected)
        self.assertEqual(review["complete_through"], 10)
        self.assertTrue(review["operator_plan_ready"])
        self.assertFalse(review["credit_execution_authorized"])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database, case_path = bound_example(root, case, campaign)
            campaign_path, selected_path = [root / name for name in ("campaign.json", "selected.json")]
            for path, payload in ((campaign_path, campaign), (selected_path, selected)):
                path.write_text(json.dumps(payload))
            operator = create_operator_plan(case_path, campaign_path, selected_path, root / "operator.md", database_path=database)
            self.assertIn("prior explicit approval", operator.read_text())
            audit = create_framework_review(case_path, campaign_path, root / "audit", selected_path, database_path=database)
            self.assertIn("Step 10", audit["review"].read_text())

    def test_missing_step_five_stops_before_x_even_when_step_ten_is_written(self):
        case, campaign, selected = example()
        del case["steps"]["5"]
        review = review_case(case, campaign, selected)
        self.assertEqual(review["ledger"][5]["status"], "pending")
        self.assertEqual(review["ledger"][10]["status"], "not_reached")
        self.assertFalse(review["operator_plan_ready"])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            complete = json.loads(json.dumps(case))
            complete["steps"]["5"] = example()[0]["steps"]["5"]
            database, case_path = bound_example(root, complete, campaign)
            stored_case = json.loads(case_path.read_text())
            del stored_case["steps"]["5"]
            case_path.write_text(json.dumps(stored_case))
            for name, payload in (("campaign.json", campaign), ("plan.json", selected)):
                (root / name).write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError, "changed approved campaign Steps 0–5"):
                create_operator_plan(case_path, root / "campaign.json", root / "plan.json", root / "operator.md", database_path=database)
            self.assertFalse((root / "operator.md").exists())

    def test_known_fact_subtraction_cannot_mark_unknown_as_answered_without_citation(self):
        case, campaign, selected = example()
        case["steps"]["7"]["coverage"][0]["status"] = "answered"
        review = review_case(case, campaign, selected)
        self.assertEqual(review["ledger"][7]["status"], "blocked")

    def test_unverified_company_blocks_paid_planning(self):
        case, campaign, selected = example()
        case["steps"]["8"]["status"] = "unresolved"
        review = review_case(case, campaign, selected)
        self.assertEqual(review["ledger"][8]["status"], "blocked")
        self.assertFalse(review["step_10_ready"])

    def test_case_brief_must_match_holistic_brief(self):
        case, campaign, selected = example()
        case["steps"]["1"]["objective"] = "Different objective"
        self.assertEqual(review_case(case, campaign, selected)["ledger"][1]["status"], "blocked")

    def test_all_needs_answered_by_known_facts_requires_no_bundle(self):
        case, campaign, selected = example()
        case["steps"]["6"] = {"search_methods": "Read supplied source", "facts": [
            {"id": "f1", "statement": "Current role is listed", "source": "Supplied page",
             "observed_at": "2026-09-18", "limitations": "May be stale"}]}
        case["steps"]["7"]["coverage"] = [{"requirement_id": "r1", "status": "answered",
                                                "reason": "Direct listing", "fact_ids": ["f1"]}]
        case["steps"]["9"]["questions"] = []
        case["steps"]["10"] = {"status": "no_bundle_needed", "selected_plan_id": "p1",
                               "evidence_steps": [], "reason": "Known fact is sufficient"}
        review = review_case(case, campaign, selected)
        self.assertTrue(review["operator_plan_ready"])
        self.assertEqual(case["steps"]["10"]["status"], "no_bundle_needed")

    def test_capability_gap_is_visible_without_invented_x(self):
        case, campaign, selected = example()
        case["steps"]["10"] = {"status": "capability_gap", "selected_plan_id": "p1",
                               "evidence_steps": [], "capability_gaps": [
                                   {"requirement_id": "r1", "reason": "No suitable fixed-price X"}]}
        self.assertEqual(review_case(case, campaign, selected)["ledger"][10]["status"], "complete")

    def test_unselected_x_and_over_budget_x_are_rejected(self):
        case, campaign, selected = example()
        case["steps"]["10"]["evidence_steps"][0]["x_id"] = "X-E1A96F2F37"
        review = review_case(case, campaign, selected)
        self.assertEqual(review["ledger"][10]["status"], "blocked")
        case["steps"]["10"]["evidence_steps"][0]["x_id"] = "X-95D4EAD80A"
        selected["campaign_brief"]["volume_and_budget"]["maximum_credits_per_row"] = 0
        review = review_case(case, campaign, selected)
        self.assertIn("credit cap", review["ledger"][10]["note"])

    def test_no_data_cannot_be_called_negative_evidence(self):
        case, campaign, selected = example()
        case["steps"]["11"] = {
            "action": "stop_negative", "decision_reason": "No result", "assessor": "Analyst",
            "evidence": [{"id": "e1", "source": "Clay", "observed_at": "2026-09-18",
                          "factual_result": "No data returned", "status": "no_data"}],
            "assessments": [{"evidence_id": "e1", "interpretation": "No need", "requirement_id": "r1",
                             "verdict": "contradicts"}],
        }
        review = review_case(case, campaign, selected)
        self.assertEqual(review["ledger"][11]["status"], "blocked")
        self.assertIn("not evidence for a definitive decision", review["ledger"][11]["note"])

    def test_factual_evidence_and_separate_assessment_can_finish_step_eleven(self):
        case, campaign, selected = example()
        case["steps"]["11"] = {
            "action": "stop_reasonable_assurance", "decision_reason": "Relevant current posting",
            "assessor": "Analyst",
            "evidence": [{"id": "e1", "source": "Approved Clay result", "observed_at": "2026-09-18",
                          "factual_result": "VP Engineering role posted 2 days ago", "status": "found"}],
            "assessments": [{"evidence_id": "e1", "requirement_id": "r1",
                             "interpretation": "Supports an active leadership need",
                             "verdict": "supports"}],
        }
        self.assertTrue(review_case(case, campaign, selected)["decision_complete"])

    def test_selected_campaign_must_have_human_selection(self):
        case, campaign, selected = example()
        campaign["selection_id"] = None
        self.assertEqual(review_case(case, campaign, selected)["ledger"][0]["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
