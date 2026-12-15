#!/usr/bin/env python3

import json
import tempfile
import unittest
from pathlib import Path

from benchmark_report import render


class BenchmarkReportTest(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.directory = Path(self.temporary_directory.name)
        for pair, (base, head) in enumerate(((1, 1.1), (2, 1.8), (1, 1.3)), 1):
            for revision, wall in (("base", base), ("head", head)):
                path = self.directory / str(pair) / revision / "benchmark/results.json"
                path.parent.mkdir(parents=True)
                path.write_text(json.dumps({
                    "schema_version": 1,
                    "runs": 1,
                    "formulae": ["hello"],
                    "samples": [{
                        "operation": "install",
                        "workload": "fully_warm",
                        "batch_size": 1,
                        "wall_time_seconds": wall,
                        "phase_totals_microseconds": {"startup": 0 if revision == "base" else 1000},
                    }],
                }))

    def test_paired_median_range_and_zero_base(self):
        report = render(self.directory, "test runner")
        self.assertIn("| install fully warm (1) / wall | +10.0% (-10.0% to +30.0%) | 1000.0 | 1300.0 |", report)
        self.assertIn("| install fully warm (1) / startup | N/A (zero base) | 0.0 | 1.0 |", report)
        self.assertIn("install fully warm (1)           |++         +10.0%", report)

    def test_negative_changes_are_shown_to_the_left(self):
        for pair in range(1, 4):
            path = self.directory / str(pair) / "head/benchmark/results.json"
            sample = json.loads(path.read_text())
            sample["samples"][0]["wall_time_seconds"] = 0.5
            path.write_text(json.dumps(sample))
        report = render(self.directory, "test runner")
        self.assertIn("install fully warm (1) ----------|           -50.0%", report)

    def test_details_table_is_collapsed_below_chart(self):
        report = render(self.directory, "test runner")
        self.assertIn(
            "```\n\n<details>\n<summary>Phase and wall-time comparison</summary>\n\n"
            "| Workload / metric | Paired change (range) | Base ms | PR ms |",
            report,
        )
        self.assertTrue(report.endswith("\n\n</details>\n"))

    def test_mismatched_formulae_are_rejected(self):
        path = self.directory / "3/head/benchmark/results.json"
        report = json.loads(path.read_text())
        report["formulae"] = ["different"]
        path.write_text(json.dumps(report))
        with self.assertRaisesRegex(ValueError, "Formulae or workloads differ"):
            render(self.directory, "test runner")


if __name__ == "__main__":
    unittest.main()
