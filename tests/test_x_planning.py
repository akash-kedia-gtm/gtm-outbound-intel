import unittest

from company_intelligence.reasoning.x_planning import BundleProposal, XBundlePlanner
from company_intelligence.schemas import CatalogueCapability, EvidenceRequirement, Run


def capability(x_id, applies_to="Company", cost=1.0, input_requirements=None):
    return CatalogueCapability(
        x_id=x_id, canonical_name=x_id, provider="Mock", applies_to=applies_to,
        capability_type="search", capability_summary="Test capability", estimated_cost=cost,
        cost_unit="credits_per_row", input_requirements=input_requirements or [],
    )


class XBundlePlanningTests(unittest.TestCase):
    def setUp(self):
        self.run = Run(company_id="company-1", campaign_id="campaign-1", budget=10, budget_used=2)
        self.requirement = EvidenceRequirement(c_id="criterion-1", requirement_text="Recent API activity")
        self.planner = XBundlePlanner([capability("X-1", cost=2), capability("X-2", cost=3)])

    def test_valid_bundle_has_exact_cost_and_order(self):
        outcome = self.planner.plan(
            self.run, self.requirement, "Company", ["X-1", "X-2"],
            BundleProposal(["X-1", "X-2"], "Together they cover activity and hiring.", ["X-1", "X-2"]),
        )
        self.assertIsNone(outcome.capability_gap)
        self.assertEqual(outcome.bundle.estimated_cost, 5)
        self.assertEqual(outcome.bundle.execution_order, ["X-1", "X-2"])

    def test_no_candidates_becomes_capability_gap(self):
        outcome = self.planner.plan(self.run, self.requirement, "Company", [], None)
        self.assertIsNone(outcome.bundle)
        self.assertEqual(outcome.capability_gap.evidence_requirement_id, self.requirement.evidence_requirement_id)

    def test_duplicate_and_over_budget_bundles_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.planner.plan(
                self.run, self.requirement, "Company", ["X-1", "X-2"],
                BundleProposal(["X-1", "X-1"], "Duplicate", ["X-1", "X-1"]),
            )
        with self.assertRaisesRegex(ValueError, "only 8 remains"):
            XBundlePlanner([capability("X-9", cost=9)]).plan(
                self.run, self.requirement, "Company", ["X-9"],
                BundleProposal(["X-9"], "Too expensive", ["X-9"]),
            )

    def test_entity_type_mismatch_is_rejected(self):
        person_planner = XBundlePlanner([capability("X-person", applies_to="Person")])
        with self.assertRaisesRegex(ValueError, "applies to Person"):
            person_planner.plan(
                self.run, self.requirement, "Company", ["X-person"],
                BundleProposal(["X-person"], "Wrong scope", ["X-person"]),
            )

    def test_missing_prerequisite_is_rejected(self):
        planner = XBundlePlanner([capability("X-domain", input_requirements=["company domain"])])
        with self.assertRaisesRegex(ValueError, "unmet input requirements"):
            planner.plan(
                self.run, self.requirement, "Company", ["X-domain"],
                BundleProposal(["X-domain"], "Needs domain", ["X-domain"]), available_inputs=["company name"],
            )
        with self.assertRaisesRegex(ValueError, "unmet input requirements"):
            planner.plan(
                self.run, self.requirement, "Company", ["X-domain"],
                BundleProposal(["X-domain"], "Still needs domain", ["X-domain"]),
            )
