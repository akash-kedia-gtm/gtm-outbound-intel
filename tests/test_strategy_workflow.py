import json
import tempfile
import unittest
from pathlib import Path

from company_intelligence.strategy import create_strategy_review, register_direct_selected_campaign, select_strategy
from company_intelligence.schemas import CampaignSelection, CampaignVersion
from company_intelligence.storage import CompanyIntelligenceStore


def option(name):
    return {
        "name": name, "hypothesis": name + " hypothesis", "product_offer": "Executive search",
        "target_company_context": "India growth companies", "objective": "Choose a market motion",
        "company_decision": "Whether a company matches the campaign", "prediction_target": name + " need",
        "exclusions": ["People Intelligence"],
    }


class StrategyWorkflowTests(unittest.TestCase):
    def test_owner_selected_campaign_can_be_saved_without_fake_options_or_company(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "direct.json"
            source.write_text(json.dumps({
                "client": {"client_name": "Example Client", "client_url": "https://example-client.invalid",
                           "offer_summary": "Executive search"},
                "selected_campaign": option("Persistent leadership vacancy"),
            }))
            outputs = register_direct_selected_campaign(source, root / "saved")
            campaign = CampaignVersion.from_dict(json.loads(outputs["campaign"].read_text()))
            store = CompanyIntelligenceStore(outputs["database"])
            selection = store.get(CampaignSelection, campaign.selection_id)
            self.assertEqual(selection.status, "selected")
            self.assertEqual(len(selection.campaign_options), 1)
            self.assertIsNone(selection.company_id)
            with self.assertRaisesRegex(ValueError, "already exists"):
                register_direct_selected_campaign(source, root / "saved")

    def test_file_driven_review_and_selection_need_no_prospect(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "input.json"
            source.write_text(json.dumps({
                "client": {"client_name": "Example Client", "client_url": "https://example-client.invalid",
                           "offer_summary": "Executive search"},
                "intent": {"product_offer": "Executive search", "objective": "Develop GTM strategy"},
                "campaign_options": [option("Expansion leadership"), option("Critical vacancy")],
            }))
            outputs = create_strategy_review(source, root / "output")
            review = outputs["review"].read_text()
            selection = json.loads(outputs["selection"].read_text())
            self.assertIn("No target company is required", review)
            self.assertIn("1. Expansion leadership", review)
            self.assertIsNone(selection["company_id"])

            selected = select_strategy(
                outputs["database"], selection["selection_id"], "Critical vacancy", root / "selected.json",
            )
            self.assertEqual(json.loads(selected.read_text())["name"], "Critical vacancy")

    def test_review_requires_multiple_options(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "input.json"
            source.write_text(json.dumps({
                "client": {"client_name": "Seller", "client_url": "https://seller.example",
                           "offer_summary": "Offer"},
                "campaign_options": [option("Only option")],
            }))
            with self.assertRaisesRegex(ValueError, "at least two"):
                create_strategy_review(source, root / "output")
