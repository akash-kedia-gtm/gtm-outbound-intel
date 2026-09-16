import tempfile
import unittest
from pathlib import Path

from company_intelligence.reasoning.contracts import CampaignProposal
from company_intelligence.runtime import ClientInput, CompanyInput, KnownFactSubtractionService, create_guided_run, validate_company_input
from company_intelligence.schemas import CampaignVersion, ClientProfile, Criterion, CriterionRole, EvidenceRequirement, KnownFact, YQuestion
from company_intelligence.storage import CompanyIntelligenceStore


def campaign():
    return CampaignProposal(
        "API testing", "Campaign hypothesis", "API testing platform", "Software company",
        "Prioritize relevant accounts", "Whether fit is plausible", "API testing need",
    )


def client():
    return ClientInput("HireVeda", "https://hireveda.example", "Executive search for consequential leadership hires")


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = CompanyIntelligenceStore(Path(self.directory.name) / "run.sqlite")

    def tearDown(self):
        self.directory.cleanup()

    def test_company_input_is_normalized_and_guided_run_starts_active(self):
        run = create_guided_run(self.store, client(), CompanyInput(" Acme ", "HTTPS://ACME.EXAMPLE/", 25), campaign())
        self.assertEqual(run.status.value, "active")
        self.assertEqual(self.store.get(type(run), run.run_id).budget, 25)
        campaign_version = self.store.get(CampaignVersion, run.campaign_id)
        seller = self.store.get(ClientProfile, campaign_version.client_id)
        self.assertEqual(seller.name, "HireVeda")
        self.assertEqual(self.store.get(type(self.store.get(type(run), run.run_id)), run.run_id).company_id, run.company_id)

    def test_invalid_company_input_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "absolute http"):
            validate_company_input(CompanyInput("Acme", "acme.example", 10))
        with self.assertRaisesRegex(ValueError, "entity_type=company"):
            validate_company_input(CompanyInput("Acme", "https://acme.example", 10, entity_type="person"))
        with self.assertRaisesRegex(ValueError, "offer_summary"):
            create_guided_run(
                self.store, ClientInput("HireVeda", "https://hireveda.example", " "),
                CompanyInput("Acme", "https://acme.example", 10), campaign(),
            )

    def test_known_fact_can_satisfy_an_evidence_requirement_without_new_x(self):
        run = create_guided_run(self.store, client(), CompanyInput("Acme", "https://acme.example", 25), campaign())
        question = self.store.save(YQuestion(run.run_id, "Question", "Why"))
        criterion = self.store.save(Criterion(question.y_id, "Criterion", "Why", CriterionRole.REQUIRED))
        requirement = self.store.save(EvidenceRequirement(criterion.c_id, "Company domain"))
        fact = self.store.save(KnownFact(run.run_id, "company_domain", {"domain": "acme.example"}, "manual input"))
        coverage = KnownFactSubtractionService(self.store).apply(
            requirement, [fact], "The validated company URL directly covers the domain requirement."
        )
        self.assertEqual(self.store.get(EvidenceRequirement, requirement.evidence_requirement_id).status, "satisfied_by_known_fact")
        self.assertEqual(coverage.fact_ids, [fact.fact_id])
