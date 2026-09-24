import json
import tempfile
import unittest
from pathlib import Path

from company_intelligence.evidence_loop import review_returned_evidence
from company_intelligence.pilot_performance import create_pilot_performance_report
from company_intelligence.schemas import (
    CampaignVersion, ClientProfile, Company, Criterion, CriterionRole, EvidenceRequirement,
    EvidenceRecord, QuestionStatus, Run, XBundle, XCandidate, YQuestion,
)
from company_intelligence.storage import CompanyIntelligenceStore


class EvidenceLoopAndPilotTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.store = CompanyIntelligenceStore(self.root / "run.sqlite")
        client = self.store.save(ClientProfile("Client", "https://client.example", "Evidence platform"))
        company = self.store.save(Company("Prospect", "https://prospect.example"))
        campaign = self.store.save(CampaignVersion("Campaign", "Need", "v1", client_id=client.client_id))
        self.run = self.store.save(Run(company.company_id, campaign.campaign_id, budget=10))
        self.y = self.store.save(YQuestion(self.run.run_id, "Is the workload active?", "Changes the decision"))
        self.c = self.store.save(Criterion(
            self.y.y_id, "Current workload exists", "Required condition", CriterionRole.REQUIRED,
        ))
        self.requirement = self.store.save(EvidenceRequirement(
            self.c.c_id, "Current dated workload fact", freshness_requirement="90 days", scope="company",
        ))
        self.bundle = self.store.save(XBundle(
            self.run.run_id, ["X-CURRENT"], "Answers the current workload requirement", 1, ["X-CURRENT"],
        ))
        self.candidate = self.store.save(XCandidate(
            "Clay", "Current workload lookup", "Returns current dated workload facts", "company", 1,
            catalogue_x_id="X-CURRENT",
        ))

    def tearDown(self):
        self.directory.cleanup()

    def _input(self, status="success", result="supports"):
        return {
            "run_id": self.run.run_id,
            "evidence": [{
                "submission_id": "return-1", "action_id": "workload-lookup",
                "x_candidate_id": self.candidate.x_id, "execution_status": status,
                "literal_fact": "A dated workload was published by the company.",
                "source_url": "https://prospect.example/workload", "event_at": "2026-09-20T00:00:00+00:00",
                "observed_at": "2026-09-24T00:00:00+00:00", "actual_data_credits": 1,
                "actual_clay_actions": 1, "limitations": [],
                "entity_identity": {"company_id": self.run.company_id, "domain": "prospect.example"},
                "affected_pairs": [{"c_id": self.c.c_id, "y_id": self.y.y_id,
                                    "requirement_ids": [self.requirement.evidence_requirement_id]}],
            }],
            "assessments": [{
                "c_id": self.c.c_id, "y_id": self.y.y_id, "result": result,
                "reason": "The dated literal fact directly tests the required workload criterion.",
                "evidence_refs": ["return-1"],
            }],
            "reevaluations": [{
                "y_id": self.y.y_id, "question_status": "resolved_positive",
                "criterion_statuses": {self.c.c_id: "supported"},
                "reason": "All criteria in the affected question were reconsidered against the returned evidence.",
            }],
            "assurance_decision": {
                "action": "stop_reasonable_assurance", "current_conclusion": "The active question is supported.",
                "reason": "The material question is supported and more evidence has low expected decision value.",
                "evidence_refs": ["return-1"], "material_contradictions": [],
                "residual_uncertainty": [], "additional_cost": 0,
            },
        }

    def test_evidence_import_reassesses_every_affected_node_and_reports_pilot_metrics(self):
        source = self.root / "evidence.json"
        source.write_text(json.dumps(self._input()))
        outputs = review_returned_evidence(self.store.database_path, source, self.root / "review")
        ledger = json.loads(outputs["ledger"].read_text())
        self.assertEqual(ledger["assurance_decision"]["action"], "stop_reasonable_assurance")
        self.assertEqual(ledger["evidence"][0]["actual_clay_actions"], 1)
        self.assertEqual(self.store.get(YQuestion, self.y.y_id).status, QuestionStatus.RESOLVED_POSITIVE)
        self.assertEqual(self.store.get(Criterion, self.c.c_id).status.value, "supported")
        performance = create_pilot_performance_report(self.store.database_path, self.root / "performance")
        metrics = json.loads(performance["metrics"].read_text())
        self.assertEqual(metrics["found_rate"], 1.0)
        self.assertEqual(metrics["requirement_resolution_yield"], 1.0)
        self.assertEqual(metrics["y_resolution_yield"], 1.0)
        self.assertIsNone(metrics["decision_change_yield"])
        self.assertEqual(metrics["stop_decision_rate"], 1.0)
        self.assertEqual(metrics["cost_per_resolved_y"], 1.0)
        self.assertIsNone(metrics["false_positive_rate"])

    def test_no_data_cannot_be_interpreted_as_support(self):
        source = self.root / "evidence.json"
        source.write_text(json.dumps(self._input(status="no_data", result="supports")))
        with self.assertRaisesRegex(ValueError, "No-data or provider-error"):
            review_returned_evidence(self.store.database_path, source, self.root / "review")
        self.assertEqual(self.store.list_for_run(EvidenceRecord, self.run.run_id), [])
        self.assertEqual(self.store.get(Run, self.run.run_id).budget_used, 0)


if __name__ == "__main__":
    unittest.main()
