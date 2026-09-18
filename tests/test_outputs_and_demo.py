import json
import tempfile
import unittest
from pathlib import Path

from company_intelligence.demo import run_demo


class OutputsAndDemoTests(unittest.TestCase):
    def test_demo_creates_database_json_and_readable_report(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            outputs = run_demo(Path(temporary_directory))
            snapshot = json.loads(outputs["json"].read_text())
            report = outputs["report"].read_text()

            self.assertTrue(outputs["database"].exists())
            self.assertEqual(snapshot["client"]["name"], "Example Client")
            self.assertEqual(snapshot["company"]["name"], "Acme")
            self.assertEqual(snapshot["run"]["final_outcome"], "stop_reasonable_assurance")
            self.assertEqual(snapshot["evidence"][0]["normalized_result"], {"public_api_release": True})
            self.assertIn("# Company Intelligence Run Report", report)
            self.assertIn("stop_reasonable_assurance", report)
