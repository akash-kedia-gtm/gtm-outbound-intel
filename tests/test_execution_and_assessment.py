import tempfile
import unittest
from pathlib import Path

from company_intelligence.execution import (
    AssessmentProposal, EvidenceAssessmentService, EvidenceExecutionService,
    MockEvidenceProvider, MockEvidenceResponse,
)
from company_intelligence.schemas import (
    AssessmentResult, CampaignVersion, Company, Criterion, CriterionRole,
    EvidenceRequirement, ExecutionStatus, Run, XCandidate, YQuestion,
)
from company_intelligence.storage import CompanyIntelligenceStore


class ExecutionAndAssessmentTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.store = CompanyIntelligenceStore(Path(self.temporary_directory.name) / "run.sqlite")
        company = self.store.save(Company("Acme", "https://acme.example"))
        campaign = self.store.save(CampaignVersion("API testing", "API need", "v1"))
        self.run = self.store.save(Run(company.company_id, campaign.campaign_id, budget=10))
        self.question = self.store.save(YQuestion(
            self.run.run_id, "Does Acme actively build APIs?", "API work is necessary for the offer."
        ))
        self.criterion = self.store.save(Criterion(
            self.question.y_id, "Public API activity exists.", "It is observable evidence.", CriterionRole.REQUIRED
        ))
        self.store.save(EvidenceRequirement(self.criterion.c_id, "Recent public API evidence"))
        self.candidate = self.store.save(XCandidate(
            provider="Mock jobs", capability_name="API activity search", capability_summary="Returns factual activity.",
            entity_type="company", estimated_cost=2,
        ))

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_mock_execution_persists_facts_and_charges_actual_cost(self):
        provider = MockEvidenceProvider({self.candidate.x_id: MockEvidenceResponse(
            ExecutionStatus.SUCCESS,
            raw_result={"snippet": "Released public API v2"},
            normalized_result={"public_api_release": True},
        )})
        evidence = EvidenceExecutionService(self.store, provider).execute(self.run.run_id, self.candidate)

        self.assertEqual(evidence.normalized_result, {"public_api_release": True})
        self.assertNotIn("supports", str(evidence.raw_result))
        self.assertEqual(self.store.get(Run, self.run.run_id).budget_used, 2)

    def test_collective_assessment_links_evidence_to_one_criterion(self):
        provider = MockEvidenceProvider({self.candidate.x_id: MockEvidenceResponse(
            ExecutionStatus.SUCCESS, {"snippet": "API v2 release"}, {"public_api_release": True}
        )})
        evidence = EvidenceExecutionService(self.store, provider).execute(self.run.run_id, self.candidate)

        assessment = EvidenceAssessmentService(self.store).assess(
            self.criterion, self.question, [evidence],
            AssessmentProposal(AssessmentResult.SUPPORTS, "The release is direct factual support."),
        )
        self.assertEqual(assessment.e_ids, [evidence.e_id])
        self.assertEqual(assessment.result, AssessmentResult.SUPPORTS)

    def test_no_data_cannot_be_relabelled_as_negative_evidence(self):
        evidence = EvidenceExecutionService(self.store, MockEvidenceProvider({})).execute(
            self.run.run_id, self.candidate
        )
        with self.assertRaisesRegex(ValueError, "cannot be interpreted"):
            EvidenceAssessmentService(self.store).assess(
                self.criterion, self.question, [evidence],
                AssessmentProposal(AssessmentResult.CONTRADICTS, "No data means no API activity."),
            )
