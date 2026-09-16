import tempfile
import unittest
from pathlib import Path

from company_intelligence.reasoning.assurance import PathwayActivationService
from company_intelligence.schemas import CampaignVersion, Company, Criterion, CriterionRole, Run, YQuestion
from company_intelligence.storage import CompanyIntelligenceStore


class PathwayRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.directory.name) / "run.sqlite"
        store = CompanyIntelligenceStore(self.database_path)
        company = store.save(Company("Acme", "https://acme.example"))
        campaign = store.save(CampaignVersion("Campaign", "Need", "v1"))
        self.run = store.save(Run(company.company_id, campaign.campaign_id, budget=10))
        self.question = store.save(YQuestion(
            self.run.run_id, "Does the campaign condition hold?", "Decision relevant.",
            pathway_ids=["public_evidence", "alternative_evidence"],
        ))
        self.primary = store.save(Criterion(
            self.question.y_id, "Public evidence exists.", "Primary route.", CriterionRole.REQUIRED,
            pathway_id="public_evidence",
        ))
        self.alternative = store.save(Criterion(
            self.question.y_id, "Alternative evidence exists.", "Fallback route.", CriterionRole.ALTERNATIVE,
            pathway_id="alternative_evidence",
        ))
        self.store = store

    def tearDown(self):
        self.directory.cleanup()

    def test_pathway_switch_survives_reopening_the_database(self):
        service = PathwayActivationService(self.store)
        first = service.activate(self.run, self.question, [self.primary, self.alternative], "public_evidence", "Begin with direct public evidence.")
        reopened_store = CompanyIntelligenceStore(self.database_path)
        reopened_run = reopened_store.get(Run, first.run_id)
        reopened_question = reopened_store.get(YQuestion, self.question.y_id)
        reopened_criteria = reopened_store.list_by(Criterion, "y_id", self.question.y_id)

        second = PathwayActivationService(reopened_store).activate(
            reopened_run, reopened_question, reopened_criteria, "alternative_evidence",
            "The primary pathway did not resolve the question; activate the defined fallback.",
        )
        self.assertEqual(second.active_pathway_id, "alternative_evidence")
        self.assertEqual(second.active_y_id, self.question.y_id)
        history = reopened_store.run_history(second.run_id)
        self.assertEqual([event.to_state for event in history], ["pathway:public_evidence", "pathway:alternative_evidence"])
        self.assertEqual(history[-1].affected_object_ids, [self.question.y_id, self.alternative.c_id])

    def test_invalid_pathway_cannot_be_activated(self):
        with self.assertRaisesRegex(ValueError, "must belong to the Y"):
            PathwayActivationService(self.store).activate(
                self.run, self.question, [self.primary, self.alternative], "invented_pathway", "Invalid route",
            )
