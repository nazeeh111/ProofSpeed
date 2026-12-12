"""Cross-check published tables against the validated raw evidence."""
import re
import unittest

from bench.cases import ROOT
from bench.projects import project_runs, run_index
from bench.tables import render as comparisons


class PublicEvidence(unittest.TestCase):
    def test_paired_changes_are_not_averaged_ratios(self):
        from bench.project_tables import time_changes
        result = time_changes([20, 100, 200, 100], [10, 120, 100, 90], lambda x: x)
        self.assertEqual(result, ("−5.00%", "−50.00%, +20.00%, −50.00%, −10.00%"))
        with self.assertRaises(ValueError):
            time_changes([1, 2], [3], lambda x: x)

    def test_live_comparisons(self):
        self.assertEqual((ROOT / "docs/results.md").read_text(), comparisons())

    def test_complete_build_tables(self):
        from bench.project_tables import render
        self.assertEqual((ROOT / "docs/projects.md").read_text(), render())

    def test_build_index(self):
        cases = project_runs()
        for key, item in run_index(cases).items():
            self.assertEqual(item["receipts"]["build"], key)
            self.assertEqual(cases[key]["build"]["source_run"], key)
            for part, receipt in cases[key].items():
                if part != "build":
                    self.assertEqual(receipt["build_run"], key)

    def test_local_links(self):
        for document in [*ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md"), *(ROOT / "bench").rglob("*.md")]:
            for dest in re.findall(r"\]\(([^)]+)\)", document.read_text()):
                if dest.startswith(("https:", "http:", "mailto:", "#")):
                    continue
                target = (document.parent / dest.split("#", 1)[0]).resolve()
                self.assertTrue(target.is_relative_to(ROOT) and target.exists(), (document, dest))
