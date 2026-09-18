import json
import tempfile
import unittest
from pathlib import Path

from company_intelligence.campaign_framework import (
    approve_campaign_frame, require_approved_frame, review_campaign_frame, start_company_case_file,
)
from company_intelligence.framework_workflow import create_framework_review, create_operator_plan
from company_intelligence.schemas import CampaignFramework, CampaignSelection, CampaignVersion, Run
from company_intelligence.storage import CompanyIntelligenceStore
from test_framework_workflow import bound_example, example


class CampaignFrameworkTests(unittest.TestCase):
    def test_campaign_approval_is_complete_versioned_and_immutable(self):
        case, campaign, _ = example()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database, case_path = bound_example(root, case, campaign)
            store = CompanyIntelligenceStore(database)
            saved_case = json.loads(case_path.read_text())
            frame = store.get(CampaignFramework, saved_case["campaign_framework_id"])
            self.assertEqual(frame.steps, {str(i): case["steps"][str(i)] for i in range(6)})
            self.assertEqual(store.get(Run, saved_case["run_id"]).campaign_framework_id, frame.framework_id)
            with self.assertRaisesRegex(ValueError, "already has an approved frame"):
                approve_campaign_frame(store, campaign["campaign_id"], frame.steps, "Other reviewer")
            with self.assertRaisesRegex(ValueError, "immutable"):
                store.update(frame)
            changed = store.get(CampaignFramework, frame.framework_id)
            changed.steps["2"]["customer_outcome"] = "Different value"
            with store._connection() as connection:
                connection.execute("UPDATE campaign_frameworks SET payload = ? WHERE id = ?",
                                   (json.dumps(changed.to_dict()), changed.framework_id))
            with self.assertRaisesRegex(ValueError, "changed since approval"):
                require_approved_frame(store, campaign["campaign_id"], changed.framework_id)

    def test_review_and_operator_plan_reject_case_and_campaign_substitution(self):
        case, campaign, selected = example()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database, case_path = bound_example(root, case, campaign)
            campaign_path = root / "campaign.json"
            plan_path = root / "selected.json"
            campaign_path.write_text(json.dumps(campaign))
            plan_path.write_text(json.dumps(selected))
            saved = json.loads(case_path.read_text())
            saved["steps"]["3"]["conditions"][0]["condition"] = "Swapped condition"
            case_path.write_text(json.dumps(saved))
            with self.assertRaisesRegex(ValueError, "changed approved campaign Steps 0–5"):
                create_framework_review(case_path, campaign_path, root / "audit", plan_path, database_path=database)
            with self.assertRaisesRegex(ValueError, "changed approved campaign Steps 0–5"):
                create_operator_plan(case_path, campaign_path, plan_path, root / "operator.md", database_path=database)
            self.assertFalse((root / "audit").exists())
            self.assertFalse((root / "operator.md").exists())
            saved["steps"]["3"] = case["steps"]["3"]
            case_path.write_text(json.dumps(saved))
            changed_campaign = dict(campaign, hypothesis="Changed hypothesis")
            campaign_path.write_text(json.dumps(changed_campaign))
            with self.assertRaisesRegex(ValueError, "Campaign export differs"):
                create_framework_review(case_path, campaign_path, root / "audit", plan_path, database_path=database)

    def test_incomplete_frame_cannot_be_approved_or_start_company(self):
        case, campaign, _ = example()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database, case_path = bound_example(root, case, campaign)
            store = CompanyIntelligenceStore(database)
            steps = {str(i): case["steps"][str(i)] for i in range(5)}
            self.assertFalse(review_campaign_frame(store, campaign["campaign_id"], steps)["ready_for_approval"])
            with self.assertRaisesRegex(ValueError, "incomplete at Step 5"):
                approve_campaign_frame(store, campaign["campaign_id"], steps, "Test reviewer")
            other = CampaignVersion("Other", "Other hypothesis", "v1")
            store.save(other)
            with self.assertRaisesRegex(ValueError, "human-selected"):
                review_campaign_frame(store, other.campaign_id, steps)
            frame_id = json.loads(case_path.read_text())["campaign_framework_id"]
            with self.assertRaisesRegex(ValueError, "already exists"):
                start_company_case_file(database, campaign["campaign_id"], frame_id,
                                        "plan-selection-one",
                                        "Another", "https://another.example", 0, case_path)
            with store._connection() as connection:
                before = connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
            with self.assertRaisesRegex(ValueError, "selected plan"):
                start_company_case_file(database, campaign["campaign_id"], frame_id,
                                        "missing-plan", "Another", "https://another.example", 0,
                                        root / "should-not-exist.json")
            with store._connection() as connection:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0], before)
            self.assertFalse((root / "should-not-exist.json").exists())

    def test_review_rejects_plan_export_different_from_stored_choice(self):
        case, campaign, selected = example()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database, case_path = bound_example(root, case, campaign)
            campaign_path = root / "campaign.json"
            plan_path = root / "selected.json"
            campaign_path.write_text(json.dumps(campaign))
            selected["selected_plan"]["plan_id"] = "different-route"
            plan_path.write_text(json.dumps(selected))
            with self.assertRaisesRegex(ValueError, "differs from the stored human choice"):
                create_framework_review(case_path, campaign_path, root / "audit", plan_path,
                                        database_path=database)
            with self.assertRaisesRegex(ValueError, "differs from the stored human choice"):
                create_operator_plan(case_path, campaign_path, plan_path, root / "operator.md",
                                     database_path=database)

    def test_company_identity_and_other_campaign_framework_cannot_be_substituted(self):
        case, campaign, selected = example()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database, case_path = bound_example(root, case, campaign)
            store = CompanyIntelligenceStore(database)
            saved = json.loads(case_path.read_text())
            selected_path = root / "campaign.json"
            selected_path.write_text(json.dumps(campaign))
            saved["steps"]["8"]["domain"] = "other.example"
            case_path.write_text(json.dumps(saved))
            with self.assertRaisesRegex(ValueError, "Step 8 domain differs"):
                create_framework_review(case_path, selected_path, root / "audit", database_path=database)
            saved["steps"]["8"]["domain"] = "prospect.example"
            other_selection = store.save(CampaignSelection("client-one", [{"name": "Other"}],
                                                           selected_campaign_name="Other", status="selected"))
            other = CampaignVersion("Other", "Other hypothesis", "v1", client_id="client-one",
                                    selection_id=other_selection.selection_id)
            store.save(other)
            with self.assertRaisesRegex(ValueError, "exact campaign version"):
                require_approved_frame(store, other.campaign_id, saved["campaign_framework_id"])


if __name__ == "__main__":
    unittest.main()
