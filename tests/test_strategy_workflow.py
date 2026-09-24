import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from company_intelligence.strategy import (
    create_strategy_review, register_direct_selected_campaign, resume_exact_campaign, select_strategy,
)
from company_intelligence.schemas import CampaignSelection, CampaignVersion
from company_intelligence.storage import CompanyIntelligenceStore


def option(name):
    return {
        "name": name, "hypothesis": name + " hypothesis", "product_offer": "Executive search",
        "target_company_context": "India growth companies", "objective": "Choose a market motion",
        "company_decision": "Whether a company matches the campaign", "prediction_target": name + " need",
        "exclusions": ["People Intelligence"],
        "evaluation": {
            "outcome_fit": "Strong link to the customer outcome",
            "observability": "Public company evidence can be inspected",
            "repeatability": "The need can recur across accounts",
            "market_breadth": "A broad enough company segment exists",
            "sales_friction": "The buyer motion has manageable friction",
            "signal_diversity": "Several evidence families can test it",
            "risk": "Proxy evidence can still create false positives",
        },
    }


def run_manifest(mode="fresh"):
    value = {"mode": mode, "client_workspace": "/client/example", "repository_revision": "test-sha",
             "declared_by": "Test owner", "source_campaign": None}
    if mode == "resume_exact_version":
        value["source_campaign"] = {"campaign_id": "campaign-id", "version": "v1", "content_sha256": "abc"}
    return value


class StrategyWorkflowTests(unittest.TestCase):
    def test_owner_selected_campaign_can_be_saved_without_fake_options_or_company(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "direct.json"
            source.write_text(json.dumps({
                "run_manifest": run_manifest(),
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
                "run_manifest": run_manifest(),
                "client": {"client_name": "Example Client", "client_url": "https://example-client.invalid",
                           "offer_summary": "Executive search"},
                "intent": {"product_offer": "Executive search", "objective": "Develop GTM strategy"},
                "campaign_options": [option("Campaign {}".format(index)) for index in range(1, 11)],
            }))
            outputs = create_strategy_review(source, root / "output")
            review = outputs["review"].read_text()
            selection = json.loads(outputs["selection"].read_text())
            self.assertIn("No target company is required", review)
            self.assertIn("1. Campaign 1", review)
            self.assertIsNone(selection["company_id"])

            selected = select_strategy(
                outputs["database"], selection["selection_id"], "Campaign 10", root / "selected.json",
            )
            self.assertEqual(json.loads(selected.read_text())["name"], "Campaign 10")

    def test_review_requires_multiple_options(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "input.json"
            source.write_text(json.dumps({
                "run_manifest": run_manifest(),
                "client": {"client_name": "Seller", "client_url": "https://seller.example",
                           "offer_summary": "Offer"},
                "campaign_options": [option("Only option")],
            }))
            with self.assertRaisesRegex(ValueError, "at least 10"):
                create_strategy_review(source, root / "output")

    def test_declared_manifest_file_flows_into_strategy_review(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            manifest = root / "run_manifest.json"
            manifest.write_text(json.dumps(run_manifest()))
            source = root / "input.json"
            source.write_text(json.dumps({
                "client": {"client_name": "Seller", "client_url": "https://seller.example",
                           "offer_summary": "Offer"},
                "campaign_options": [option("Campaign {}".format(index)) for index in range(1, 11)],
            }))
            outputs = create_strategy_review(source, root / "output", manifest)
            saved = json.loads(outputs["run_manifest"].read_text())
            self.assertEqual(saved["mode"], "fresh")
            self.assertEqual(saved["repository_revision"], "test-sha")

    def test_resume_requires_exact_stored_campaign_hash(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "direct.json"
            source.write_text(json.dumps({
                "run_manifest": run_manifest(),
                "client": {"client_name": "Example Client", "client_url": "https://example.invalid",
                           "offer_summary": "Executive search"},
                "selected_campaign": option("Persistent leadership vacancy"),
            }))
            saved = register_direct_selected_campaign(source, root / "fresh")
            campaign_data = json.loads(saved["campaign"].read_text())
            digest = hashlib.sha256(json.dumps(
                campaign_data, sort_keys=True, separators=(",", ":"),
            ).encode()).hexdigest()
            manifest = run_manifest("resume_exact_version")
            manifest["source_campaign"] = {
                "campaign_id": campaign_data["campaign_id"],
                "version": campaign_data["version"], "content_sha256": digest,
            }
            manifest_path = root / "resume.json"
            manifest_path.write_text(json.dumps(manifest))
            resumed = resume_exact_campaign(saved["database"], manifest_path, root / "resumed")
            self.assertEqual(json.loads(resumed["campaign"].read_text()), campaign_data)

            manifest["source_campaign"]["content_sha256"] = "wrong-hash"
            manifest_path.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "hash does not match"):
                resume_exact_campaign(saved["database"], manifest_path, root / "bad-resume")
