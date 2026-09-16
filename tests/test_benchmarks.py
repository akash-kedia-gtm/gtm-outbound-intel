import json
import tempfile
import unittest
from pathlib import Path

from company_intelligence.benchmarks import run_assurance_benchmarks


class BenchmarkTests(unittest.TestCase):
    def test_all_assurance_outcomes_have_a_repeatable_controlled_proof(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            outputs = run_assurance_benchmarks(Path(temporary_directory))
            summary = json.loads(outputs["summary"].read_text())
            self.assertEqual(set(summary), {"continue", "reasonable_assurance", "unresolved", "negative_assurance"})
            self.assertEqual(summary["continue"]["action"], "continue")
            self.assertEqual(summary["continue"]["run_status"], "active")
            self.assertEqual(summary["reasonable_assurance"]["action"], "stop_reasonable_assurance")
            self.assertEqual(summary["unresolved"]["action"], "stop_unresolved")
            self.assertEqual(summary["negative_assurance"]["action"], "stop_negative_assurance")
            for entry in summary.values():
                self.assertTrue(Path(entry["json"]).exists())
                self.assertTrue(Path(entry["report"]).exists())
