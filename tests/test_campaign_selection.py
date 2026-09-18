import tempfile
import unittest
from pathlib import Path

from company_intelligence.reasoning.contracts import CampaignIntent, CampaignProposal
from company_intelligence.reasoning.planning import StaticReasoningProvider
from company_intelligence.runtime import CampaignSelectionService, ClientInput, CompanyInput, start_prospect_run
from company_intelligence.schemas import CampaignSelection, CampaignVersion, Run
from company_intelligence.storage import CompanyIntelligenceStore


def proposal(name, hypothesis):
    return CampaignProposal(
        name, hypothesis, "Executive search", "India growth company", "Prioritize accounts",
        "Whether the prospect merits pursuit", "A material hiring need", exclusions=["People Intelligence"],
    )


class CampaignSelectionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = CompanyIntelligenceStore(Path(self.directory.name) / "run.sqlite")
        self.options = [proposal("Fresh leadership opening", "New senior role suggests a search need."),
                        proposal("Expansion pressure", "Expansion may create leadership-search demand.")]
        self.service = CampaignSelectionService(self.store, StaticReasoningProvider(self.options, [], {}, {}))

    def tearDown(self):
        self.directory.cleanup()

    def test_operator_selects_one_stored_option_before_a_run_is_created(self):
        selection = self.service.propose(
            ClientInput("Example Client", "https://example-client.invalid", "Executive search"),
            CampaignIntent(product_offer="Executive search", objective="Find qualified prospects"),
        )
        self.assertEqual(selection.status, "proposed")
        self.assertIsNone(selection.company_id)
        self.assertEqual([item["name"] for item in selection.campaign_options],
                         ["Fresh leadership opening", "Expansion pressure"])
        self.assertIsNone(self.store.get(Run, selection.selection_id))

        campaign = self.service.choose(selection.selection_id, "Expansion pressure")
        saved_selection = self.store.get(CampaignSelection, selection.selection_id)
        self.assertEqual(saved_selection.selected_campaign_name, "Expansion pressure")
        self.assertEqual(campaign.selection_id, selection.selection_id)
        with self.assertRaisesRegex(ValueError, "approved framework"):
            start_prospect_run(self.store, campaign.campaign_id,
                               CompanyInput("Prospect Co", "https://prospect.example", 8),
                               "missing-frame", "missing-plan")
        with self.store._connection() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0], 0)

    def test_operator_cannot_select_an_unproposed_campaign_or_select_twice(self):
        selection = self.service.propose(
            ClientInput("Example Client", "https://example-client.invalid", "Executive search"),
            CampaignIntent(),
        )
        with self.assertRaisesRegex(ValueError, "one of the proposed"):
            self.service.choose(selection.selection_id, "Invented campaign")
        self.service.choose(selection.selection_id, "Fresh leadership opening")
        with self.assertRaisesRegex(ValueError, "already been selected"):
            self.service.choose(selection.selection_id, "Expansion pressure")
