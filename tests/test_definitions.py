"""Cross-check the two source profiles against the independently recorded builds."""
from copy import deepcopy
from unittest import TestCase

from bench.cases import ROOT
from bench.definitions import validate, TARGETS
from bench.graph import BASE, reference
from bench.scan_receipts import validate as check_scan
from proofspeed_cli.check import FOUNDATIONS
from proofspeed_cli.run import Rejected, read


class Definitions(TestCase):
    def test_provenance(self):
        cases = [("grh", "48956984652", "48965626689", 650),
                 ("grh-compact", "48960677717", "48965626960", 51)]
        for ed, graph_id, library_id, line in cases:
            row = read(ROOT / "results/definitions" / (ed + ".json"))
            build = reference(BASE, row["build_run"])
            validate(row, build)
            graph = read(BASE / (graph_id + ".json"))
            self.assertEqual(graph["build_run"], row["build_run"])
            [module] = [r for r in graph["tree"]["modules"] if r["module"] == TARGETS[ed][0]]
            self.assertEqual(row["checked"], module["count"])
            self.assertEqual(row["source_sha256"], module["source_sha256"])
            self.assertEqual(row["objects"], read(BASE / (library_id + ".json"))["objects"]["original"])
            self.assertEqual(row["definition"]["definition_location"]["line"], line)
            self.assertEqual(set(row["definition"]["axioms"]), set(FOUNDATIONS))
            bad = deepcopy(row)
            bad["definition"]["diagnostic"]["unfolds"] = 0
            with self.assertRaises(Rejected):
                validate(bad, build)
            with self.assertRaises(Rejected):
                validate({**row, "source_sha256": "0" * 64}, build)

    def test_interrupted_checks_are_diagnostic(self):
        source = read(ROOT / "results/definitions/grh.json")
        for run in ("48990294245", "49010812551"):
            scan = read(ROOT / "results/checker-scans" / (run + ".json"))
            check_scan(scan)
            identity = scan["checker-scan"]
            self.assertEqual(identity["objects"], source["objects"])
            self.assertEqual(identity["focus"], source["module"])
            item = scan["focused-check"]
            self.assertEqual(item["last_logged_addition"], "defnDecl " + source["definition"]["name"])
            self.assertEqual(item["stop"], "timeout")
            bad = {**item, "seconds": 1}
            with self.assertRaises(Rejected):
                check_scan({**scan, "focused-check": bad, "stop.0": bad})
