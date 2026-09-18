import tempfile
import unittest
from pathlib import Path

from company_intelligence.execution import ManualClayEvidenceService, ManualEvidenceSubmission
from company_intelligence.outputs import render_clay_operator_plan
from company_intelligence.schemas import (
    CampaignVersion, ClientProfile, Company, Criterion, CriterionRole, EvidenceRequirement,
    ExecutionStatus, Run, XBundle, XCandidate, YQuestion,
)
from company_intelligence.storage import CompanyIntelligenceStore


class ManualClayLoopTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = CompanyIntelligenceStore(Path(self.directory.name) / "run.sqlite")
        client = self.store.save(ClientProfile("Example Client", "https://example-client.invalid", "Executive search"))
        company = self.store.save(Company("Prospect Co", "https://prospect.example"))
        campaign = self.store.save(CampaignVersion("Expansion hypothesis", "Need", "v1", client_id=client.client_id))
        self.run = self.store.save(Run(company.company_id, campaign.campaign_id, 10))
        question = self.store.save(YQuestion(self.run.run_id, "Is expansion occurring?", "Campaign condition."))
        criterion = self.store.save(Criterion(question.y_id, "Expansion evidence exists.", "Observable.", CriterionRole.REQUIRED))
        self.requirement = self.store.save(EvidenceRequirement(criterion.c_id, "Recent expansion evidence"))
        self.bundle = self.store.save(XBundle(self.run.run_id, ["X-NEWS"], "Directly answers expansion evidence.", 2, ["X-NEWS"]))
        self.candidate = self.store.save(XCandidate(
            "Clay provider", "Company news search", "Find recent company expansion news.", "company", 2,
            catalogue_x_id="X-NEWS", input_requirements=["company domain"],
        ))

    def tearDown(self):
        self.directory.cleanup()

    def test_operator_plan_names_exact_clay_capability_and_return_template(self):
        plan = render_clay_operator_plan(self.store, self.run, self.requirement, self.bundle, [self.candidate])
        self.assertIn("Client / seller: Example Client", plan)
        self.assertIn("Company news search [X-NEWS]", plan)
        self.assertIn("x_candidate_id", plan)
        self.assertIn("no_data", plan)

    def test_manual_clay_result_is_recorded_without_automatic_assessment(self):
        evidence = ManualClayEvidenceService(self.store).record(
            self.run, self.bundle, self.candidate,
            ManualEvidenceSubmission(ExecutionStatus.SUCCESS, {"headline": "Expansion"}, {"expansion": True}, 1.5),
        )
        self.assertEqual(evidence.source, "manual:clay:Clay provider")
        self.assertEqual(self.store.get(Run, self.run.run_id).budget_used, 1.5)
        with self.assertRaisesRegex(ValueError, "already has a recorded"):
            ManualClayEvidenceService(self.store).record(
                self.run, self.bundle, self.candidate,
                ManualEvidenceSubmission(ExecutionStatus.NO_DATA, {}, {}, 0),
            )
