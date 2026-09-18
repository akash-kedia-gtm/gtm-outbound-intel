import tempfile
import unittest
from pathlib import Path

from company_intelligence.reasoning.contracts import CampaignProposal
from company_intelligence.runtime import ClientInput, CompanyInput, KnownFactSubtractionService, create_guided_run, validate_company_input
from company_intelligence.schemas import Criterion, CriterionRole, EvidenceRequirement, KnownFact, Run, Company, YQuestion
from company_intelligence.storage import CompanyIntelligenceStore


def campaign():
    return CampaignProposal(
        "API testing", "Campaign hypothesis", "API testing platform", "Software company",
        "Prioritize relevant accounts", "Whether fit is plausible", "API testing need",
    )


def client():
    return ClientInput("Example Client", "https://example-client.invalid", "Executive search for consequential leadership hires")


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = CompanyIntelligenceStore(Path(self.directory.name) / "run.sqlite")

    def tearDown(self):
        self.directory.cleanup()

    def test_legacy_guided_run_cannot_bypass_approval(self):
        with self.assertRaisesRegex(ValueError, "retired"):
            create_guided_run(self.store, client(), CompanyInput("Acme", "https://acme.example", 25), campaign())
        with self.store._connection() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0], 0)

    def test_company_input_is_normalized(self):
        result = validate_company_input(CompanyInput(" Acme ", "HTTPS://ACME.EXAMPLE/", 25))
        self.assertEqual(result.company_name, "Acme")
        self.assertEqual(result.company_url, "https://acme.example")

    def test_invalid_company_input_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "absolute http"):
            validate_company_input(CompanyInput("Acme", "acme.example", 10))
        with self.assertRaisesRegex(ValueError, "entity_type=company"):
            validate_company_input(CompanyInput("Acme", "https://acme.example", 10, entity_type="person"))
        from company_intelligence.runtime import validate_client_input
        with self.assertRaisesRegex(ValueError, "offer_summary"):
            validate_client_input(ClientInput("Example Client", "https://example-client.invalid", " "))

    def test_known_fact_can_satisfy_an_evidence_requirement_without_new_x(self):
        from company_intelligence.schemas import CampaignVersion
        campaign_version = self.store.save(CampaignVersion("Synthetic", "Internal test", "v1"))
        company = self.store.save(Company("Acme", "https://acme.example"))
        run = self.store.save(Run(company.company_id, campaign_version.campaign_id, 25))
        question = self.store.save(YQuestion(run.run_id, "Question", "Why"))
        criterion = self.store.save(Criterion(question.y_id, "Criterion", "Why", CriterionRole.REQUIRED))
        requirement = self.store.save(EvidenceRequirement(criterion.c_id, "Company domain"))
        fact = self.store.save(KnownFact(run.run_id, "company_domain", {"domain": "acme.example"}, "manual input"))
        coverage = KnownFactSubtractionService(self.store).apply(
            requirement, [fact], "The validated company URL directly covers the domain requirement."
        )
        self.assertEqual(self.store.get(EvidenceRequirement, requirement.evidence_requirement_id).status, "satisfied_by_known_fact")
        self.assertEqual(coverage.fact_ids, [fact.fact_id])
