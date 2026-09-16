import unittest
import sqlite3

from company_intelligence.schemas import (
    AssuranceAction, CampaignBrief, CampaignVersion, CapabilityGap, Company, Criterion, CriterionRole,
    EvidenceRequirement, Run, RunStatus, TransitionEvent, XCandidate, YQuestion,
)
from company_intelligence.storage import CompanyIntelligenceStore


class StorageFoundationTests(unittest.TestCase):
    def test_company_run_and_audit_history_round_trip(self):
        with self.subTest("round trip"):
            self._assert_company_run_and_audit_history_round_trip()

    def _assert_company_run_and_audit_history_round_trip(self):
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as temporary_directory:
            from pathlib import Path
            self._run_round_trip(Path(temporary_directory))

    def _run_round_trip(self, tmp_path):
        store = CompanyIntelligenceStore(tmp_path / "company_intelligence.sqlite")
        company = store.save(Company(name="Acme", website_url="https://acme.example"))
        campaign = store.save(CampaignVersion(
            name="API testing", version="v1", hypothesis="Acme has a material API testing need."
        ))
        brief = store.save(CampaignBrief(
            campaign_id=campaign.campaign_id, product_offer="API testing platform",
            target_company_context="Software company", objective="Prioritize relevant accounts",
            company_decision="Whether campaign fit is plausible", prediction_target="API testing need",
        ))
        run = store.save(Run(company_id=company.company_id, campaign_id=campaign.campaign_id, budget=25.0))

        question = store.save(YQuestion(
            run_id=run.run_id,
            question="Does Acme have a material API testing need?",
            why_it_matters="It determines whether this campaign is relevant.",
        ))
        criterion = store.save(Criterion(
            y_id=question.y_id,
            criterion="Engineering teams are actively shipping APIs.",
            why_it_matters="This is observable support for the campaign hypothesis.",
            role=CriterionRole.REQUIRED,
        ))
        requirement = store.save(EvidenceRequirement(
            c_id=criterion.c_id,
            requirement_text="Recent evidence of API development activity.",
            freshness_requirement="within 12 months",
        ))
        capability = store.save(XCandidate(
            provider="mock", capability_name="Jobs search", capability_summary="Returns job postings.",
            entity_type="company", estimated_cost=1.0,
        ))
        gap = store.save(CapabilityGap(
            run_id=run.run_id, evidence_requirement_id=requirement.evidence_requirement_id,
            reason="No method currently covers another material evidence need.",
        ))

        event = store.record_transition(TransitionEvent(
            run_id=run.run_id, from_state="draft", to_state="active",
            reason="Company, campaign, and initial evidence requirement recorded.",
            affected_object_ids=[company.company_id, question.y_id, criterion.c_id, requirement.evidence_requirement_id, capability.x_id],
        ), next_status=RunStatus.ACTIVE)

        self.assertEqual(store.get(Company, company.company_id), company)
        self.assertEqual(store.get(CampaignBrief, brief.brief_id), brief)
        self.assertIs(store.get(Run, run.run_id).status, RunStatus.ACTIVE)
        self.assertEqual(store.list_for_run(YQuestion, run.run_id), [question])
        self.assertEqual(store.list_for_run(CapabilityGap, run.run_id), [gap])
        self.assertEqual(store.run_history(run.run_id), [event])


    def test_terminal_transition_sets_completion_time(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as temporary_directory:
            store = CompanyIntelligenceStore(Path(temporary_directory) / "company_intelligence.sqlite")
            company = store.save(Company(name="Acme", website_url="https://acme.example"))
            campaign = store.save(CampaignVersion(name="Campaign", version="v1", hypothesis="Test"))
            run = store.save(Run(company_id=company.company_id, campaign_id=campaign.campaign_id, budget=10.0))

            store.record_transition(TransitionEvent(
                run_id=run.run_id, from_state="active", to_state="stop_reasonable_assurance",
                reason="Further evidence would not materially change the decision.",
                decision_author="assurance_engine",
            ), next_status=RunStatus.COMPLETED)

            saved_run = store.get(Run, run.run_id)
            self.assertIs(saved_run.status, RunStatus.COMPLETED)
            self.assertIsNotNone(saved_run.completed_at)

    def test_campaign_selection_migration_allows_strategy_before_prospect(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as temporary_directory:
            database_path = Path(temporary_directory) / "legacy.sqlite"
            with sqlite3.connect(database_path) as connection:
                connection.execute("CREATE TABLE companies (id TEXT PRIMARY KEY, name TEXT NOT NULL, payload TEXT NOT NULL)")
                connection.execute("CREATE TABLE client_profiles (id TEXT PRIMARY KEY, name TEXT NOT NULL, payload TEXT NOT NULL)")
                connection.execute("CREATE TABLE campaign_selections (id TEXT PRIMARY KEY, client_id TEXT NOT NULL, company_id TEXT NOT NULL, status TEXT NOT NULL, payload TEXT NOT NULL)")
            CompanyIntelligenceStore(database_path)
            with sqlite3.connect(database_path) as connection:
                columns = {row[1]: row for row in connection.execute("PRAGMA table_info(campaign_selections)")}
            self.assertEqual(columns["company_id"][3], 0)
