"""A second, synthetic campaign checks that the engine is not HireVeda-plan-specific."""

import json
import tempfile
import unittest
from pathlib import Path

from company_intelligence.campaign_framework import approve_campaign_frame, start_company_case_file
from company_intelligence.framework_workflow import create_framework_review
from company_intelligence.schemas import CampaignBrief, CampaignSelection, CampaignVersion, ClientProfile
from company_intelligence.schemas import CampaignPlanSelection
from company_intelligence.plan_portfolio import _selection_digest
from company_intelligence.storage import CompanyIntelligenceStore


class PersistentVacancyCampaignTests(unittest.TestCase):
    def test_new_campaign_can_complete_steps_zero_to_five_without_presuming_a_company_result(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / "campaign.sqlite"
            store = CompanyIntelligenceStore(database)
            client = store.save(ClientProfile("Test search firm", "https://seller.example", "Executive search"))
            selection = store.save(CampaignSelection(client.client_id, [{"name": "Persistent leadership vacancy"}],
                                                      selected_campaign_name="Persistent leadership vacancy",
                                                      status="selected"))
            campaign = store.save(CampaignVersion("Persistent leadership vacancy",
                                                  "A consequential role still active after 45 days may merit specialist search",
                                                  "v1", client_id=client.client_id,
                                                  selection_id=selection.selection_id))
            brief = store.save(CampaignBrief(
                campaign.campaign_id, "Senior-leadership executive search",
                "Companies with a publicly active consequential leadership role for at least 45 days",
                "Find company-level evidence of a persistent consequential leadership mandate",
                "Whether the company merits advancement for a specialist-search conversation",
                "A potentially difficult or constrained leadership search, not proven external-search intent",
            ))
            steps = {
                "0": {"campaign_id": campaign.campaign_id,
                      "selection_reason": "A human supplied this distinct campaign hypothesis"},
                "1": {"offer": brief.product_offer, "target_context": brief.target_company_context,
                      "objective": brief.objective, "company_decision": brief.company_decision,
                      "prediction": brief.prediction_target,
                      "exclusions_note": "No people lookup, contact enrichment, or claim that age proves search difficulty"},
                "2": {"customer_outcome": "Reduce delay and hiring risk for a consequential leadership hire",
                      "why_the_offer_creates_it": "Specialist search can widen and assess the candidate market"},
                "3": {"conditions": [
                    {"id": "c_persistent", "condition": "The leadership mandate remains unresolved",
                     "why_value_depends_on_it": "An already filled mandate does not need search support"},
                    {"id": "c_consequential", "condition": "The role materially affects company outcomes",
                     "why_value_depends_on_it": "A routine role does not justify specialist search"},
                ]},
                "4": {"observables": [
                    {"id": "o_persistent", "condition_id": "c_persistent",
                     "measure": "Same role was first observed at least 45 days ago and is active now",
                     "limitations": "An old posting date or repost alone does not prove continuous activity"},
                    {"id": "o_consequential", "condition_id": "c_consequential",
                     "measure": "Role description shows strategic ownership and a narrow mandate",
                     "limitations": "A senior-sounding title alone does not establish scope"},
                ]},
                "5": {"requirements": [
                    {"id": "r_persistent", "observable_id": "o_persistent",
                     "fact_needed": "Stable role ID, first-seen date, current active status, and repost history if available",
                     "scope": "Company role", "freshness": "Current check; original role age at least 45 days",
                     "supports": "Same mandate persists", "challenges": "Identity or chronology is ambiguous",
                     "rules_out": "Role is closed or a different mandate"},
                    {"id": "r_consequential", "observable_id": "o_consequential",
                     "fact_needed": "Current description of decision scope and specialist requirements",
                     "scope": "Company role", "freshness": "Current listing",
                     "supports": "Consequential or constrained leadership mandate",
                     "challenges": "Only a title is available",
                     "rules_out": "Routine or non-leadership position"},
                ]},
            }
            frame = approve_campaign_frame(store, campaign.campaign_id, steps, "Synthetic test only")
            selected_export = {
                "campaign_id": campaign.campaign_id,
                "plan_selection": {"status": "selected", "selected_plan_id": "synthetic-route"},
                "campaign_brief": {
                    "product_offer": brief.product_offer,
                    "target_company_context": brief.target_company_context,
                    "objective": brief.objective,
                    "company_decision": brief.company_decision,
                    "prediction_target": brief.prediction_target,
                },
                "selected_plan": {"plan_id": "synthetic-route", "evidence_steps": []},
            }
            plan_selection = store.save(CampaignPlanSelection(
                campaign.campaign_id, campaign.version, "synthetic-route", selected_export,
                _selection_digest(selected_export), "Synthetic test only",
            ))
            company_case = start_company_case_file(database, campaign.campaign_id, frame.framework_id,
                                                   plan_selection.plan_selection_id,
                                                   "Example Company", "https://example.example", 0,
                                                   root / "company_case.json")
            campaign_path = root / "selected_campaign.json"
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            result = create_framework_review(company_case, campaign_path, root / "audit",
                                             database_path=database)
            ledger = json.loads(result["json"].read_text())
            self.assertEqual(ledger["complete_through"], 5)
            self.assertEqual(ledger["ledger"][6]["status"], "pending")
            self.assertFalse(ledger["operator_plan_ready"])


if __name__ == "__main__":
    unittest.main()
