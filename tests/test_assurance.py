import tempfile
import unittest
from pathlib import Path

from company_intelligence.reasoning.assurance import (
    AssuranceEngine, AssuranceProposal, ReevaluationProposal, StateReevaluationService,
)
from company_intelligence.schemas import (
    AssuranceAction, AssessmentResult, CampaignVersion, Company, Criterion, CriterionRole,
    CriterionStatus, EvidenceRecord, ExecutionStatus, QuestionStatus, Run, XCandidate, YQuestion,
)
from company_intelligence.storage import CompanyIntelligenceStore


class AssuranceTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.store = CompanyIntelligenceStore(Path(self.temporary_directory.name) / "run.sqlite")
        company = self.store.save(Company("Acme", "https://acme.example"))
        campaign = self.store.save(CampaignVersion("API testing", "API need", "v1"))
        self.run = self.store.save(Run(company.company_id, campaign.campaign_id, budget=10))
        self.question = self.store.save(YQuestion(self.run.run_id, "Is API work active?", "Needed for campaign fit."))
        self.criterion = self.store.save(Criterion(
            self.question.y_id, "Public API activity exists.", "Observable signal.", CriterionRole.REQUIRED
        ))
        candidate = self.store.save(XCandidate("Mock", "API search", "Returns facts", "company", 2))
        self.evidence = self.store.save(EvidenceRecord(
            self.run.run_id, candidate.x_id, ExecutionStatus.SUCCESS,
            {"release": "v2"}, {"api_release": True}, "mock:Mock", 2,
        ))

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_reevaluation_updates_current_y_and_c_state(self):
        updated_question = StateReevaluationService(self.store).apply(
            self.question, [self.criterion], ReevaluationProposal(
                QuestionStatus.RESOLVED_POSITIVE, {self.criterion.c_id: CriterionStatus.SUPPORTED},
                "The current pathway is sufficiently supported by the release evidence.",
            )
        )
        self.assertEqual(updated_question.status, QuestionStatus.RESOLVED_POSITIVE)
        self.assertEqual(self.store.get(Criterion, self.criterion.c_id).status, CriterionStatus.SUPPORTED)

    def test_continue_records_current_action_and_transition(self):
        decision = AssuranceEngine(self.store).decide(self.run, AssuranceProposal(
            action=AssuranceAction.CONTINUE, current_conclusion="Evidence supports API activity but not sustained demand.",
            evidence_basis=[self.evidence.e_id], reason="Hiring demand remains material.",
            residual_uncertainty=["Sustained engineering hiring demand"], next_best_evidence="Recent engineering jobs",
            expected_impact_of_more_evidence="Could change campaign priority.", additional_cost=2,
        ))
        saved_run = self.store.get(Run, self.run.run_id)
        self.assertEqual(saved_run.current_assurance_action, AssuranceAction.CONTINUE)
        self.assertEqual(saved_run.status.value, "active")
        self.assertEqual(self.store.run_history(self.run.run_id)[-1].to_state, "continue")
        self.assertEqual(decision.action, AssuranceAction.CONTINUE)

    def test_negative_assurance_closes_run_and_requires_contradiction(self):
        engine = AssuranceEngine(self.store)
        with self.assertRaisesRegex(ValueError, "material contradiction"):
            engine.decide(self.run, AssuranceProposal(
                AssuranceAction.STOP_NEGATIVE_ASSURANCE, "Not a fit", [self.evidence.e_id], "No support"
            ))
        decision = engine.decide(self.run, AssuranceProposal(
            AssuranceAction.STOP_NEGATIVE_ASSURANCE, "Not a fit", [self.evidence.e_id],
            "The observed facts conflict with the campaign condition.",
            material_contradictions=["Evidence shows no public API activity."],
        ))
        saved_run = self.store.get(Run, self.run.run_id)
        self.assertEqual(decision.action, AssuranceAction.STOP_NEGATIVE_ASSURANCE)
        self.assertEqual(saved_run.status.value, "completed")
        self.assertEqual(saved_run.final_outcome, "stop_negative_assurance")

    def test_reasonable_and_unresolved_stops_close_runs_with_their_own_basis(self):
        reasonable = AssuranceEngine(self.store).decide(self.run, AssuranceProposal(
            AssuranceAction.STOP_REASONABLE_ASSURANCE, "Sufficiently supported", [self.evidence.e_id],
            "Further evidence is unlikely to change the campaign decision.",
        ))
        self.assertEqual(reasonable.action, AssuranceAction.STOP_REASONABLE_ASSURANCE)
        self.assertEqual(self.store.get(Run, self.run.run_id).final_outcome, "stop_reasonable_assurance")

        second_company = self.store.save(Company("Other", "https://other.example"))
        second_campaign = self.store.save(CampaignVersion("Other campaign", "Need", "v1"))
        second_run = self.store.save(Run(second_company.company_id, second_campaign.campaign_id, budget=10))
        second_question = self.store.save(YQuestion(second_run.run_id, "Question", "Why"))
        second_criterion = self.store.save(Criterion(
            second_question.y_id, "Criterion", "Why", CriterionRole.REQUIRED
        ))
        second_candidate = self.store.save(XCandidate("Mock", "Search", "Facts", "company", 1))
        second_evidence = self.store.save(EvidenceRecord(
            second_run.run_id, second_candidate.x_id, ExecutionStatus.NO_DATA, {}, {}, "mock:Mock", 1,
        ))
        unresolved = AssuranceEngine(self.store).decide(second_run, AssuranceProposal(
            AssuranceAction.STOP_UNRESOLVED, "Material uncertainty remains", [second_evidence.e_id],
            "No useful evidence route remains.", residual_uncertainty=["Whether the company operates a private API"],
        ))
        self.assertEqual(unresolved.action, AssuranceAction.STOP_UNRESOLVED)
        self.assertEqual(self.store.get(Run, second_run.run_id).final_outcome, "stop_unresolved")
