import tempfile
import unittest
from pathlib import Path

from company_intelligence.reasoning.evidence_routing import EvidenceRoutingService
from company_intelligence.reasoning.x_planning import BundleProposal
from company_intelligence.schemas import (
    CatalogueCapability, CampaignVersion, Company, Criterion, CriterionRole,
    EvidenceRequirement, Run, YQuestion,
)
from company_intelligence.storage import CompanyIntelligenceStore


def capability(x_id, name, cost, inputs=None):
    return CatalogueCapability(
        x_id=x_id, canonical_name=name, provider="Provider " + x_id, applies_to="Company",
        capability_type="search", capability_summary=name + " evidence", estimated_cost=cost,
        cost_unit="credits_per_row", input_requirements=inputs or [],
    )


class EvidenceRoutingTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.store = CompanyIntelligenceStore(Path(self.temporary_directory.name) / "run.sqlite")
        company = self.store.save(Company("Acme", "https://acme.example"))
        campaign = self.store.save(CampaignVersion("API", "Need", "v1"))
        self.run = self.store.save(Run(company.company_id, campaign.campaign_id, budget=10))
        question = self.store.save(YQuestion(self.run.run_id, "Is API work active?", "Required for campaign fit."))
        criterion = self.store.save(Criterion(
            question.y_id, "Recent API activity exists.", "Observable condition.", CriterionRole.REQUIRED,
        ))
        self.requirement = self.store.save(EvidenceRequirement(criterion.c_id, "Recent API engineering activity"))
        self.catalogue = [capability("X-JOBS", "Engineering job search", 2, ["company domain"]),
                          capability("X-NEWS", "Engineering news search", 1, ["company domain"])]
        self.service = EvidenceRoutingService(self.store, self.catalogue)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_route_persists_canonical_bundle_and_executable_candidates(self):
        outcome = self.service.route(
            self.run, self.requirement, "recent engineering jobs", 
            BundleProposal(["X-JOBS"], "Jobs directly address the requirement.", ["X-JOBS"]),
            available_inputs=["company domain"], capability_types=["search"],
        )
        self.assertEqual(outcome.bundle.x_ids, ["X-JOBS"])
        self.assertEqual(outcome.bundle.estimated_cost, 2)
        self.assertEqual(outcome.execution_candidates[0].catalogue_x_id, "X-JOBS")
        self.assertEqual(outcome.execution_candidates[0].entity_type, "company")
        self.assertIsNotNone(self.store.get(type(outcome.bundle), outcome.bundle.bundle_id))

    def test_no_eligible_capability_is_saved_as_a_gap(self):
        outcome = self.service.route(
            self.run, self.requirement, "recent engineering jobs", None,
            available_inputs=[], capability_types=["search"],
        )
        self.assertIsNone(outcome.bundle)
        self.assertIsNotNone(outcome.capability_gap_id)
