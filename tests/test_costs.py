"""Keep raw source locations and generated helper costs tied to the original proof."""
import unittest

from bench.cases import ROOT
from bench.costs import CASES_TO_READ, extract, source_case, validate
from proofspeed_cli.run import Rejected, read


class Costs(unittest.TestCase):
    def test_report_of_nested_tactic(self):
        result = extract(read(ROOT / "checked/Raft/proofspeed/report.json"))
        top = result["most_allocations"][0]
        self.assertTrue(top["helper"])
        self.assertEqual(top["line"], 78)
        self.assertEqual(top["unfolds"], 903)
        self.assertGreaterEqual(top["allocations"], result["most_allocations"][1]["allocations"])

    def test_published_diagnostics(self):
        paths = list((ROOT / "results/source-costs").glob("*.json"))
        self.assertEqual({p.stem for p in paths}, set(CASES_TO_READ))
        for path in paths:
            doc = read(path)
            original = source_case(doc["case"])
            validate(doc, original)
            doc["profile"]["source_sha256"] = "0" * 64
            with self.assertRaises(Rejected):
                validate(doc, original)
