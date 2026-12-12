"""The targeted transfer study is separate from the original holdout."""
import json
from unittest import TestCase

from bench.cases import COHORT, HERE, ROOT
from bench.collect import digest
from bench.rejections import validate
from bench.report import GROUPS, control_reason, normal
from bench.tables import ORDER
from proofspeed_cli.run import read, digest as byte_digest


class Transfer(TestCase):
    def test_repeated_rejections(self):
        checks = []
        for case in COHORT["transfer"]:
            report = read(ROOT / "results/transfer-diagnostics" / (case + ".json"))
            validate(report)
            self.assertEqual(report["case"], case)
            for kind, row in report["trials"].items():
                self.assertEqual(row["stage"], row["original_stage"])
                self.assertEqual(row["stage"], "contract")
                obj = {"source_run": row["original_run"]}
                reason = control_reason(case, kind, obj, row["stage"])
                self.assertFalse(reason.startswith("Stopped at"))
                self.assertEqual(control_reason(case, kind, {}, row["stage"]), "Stopped at contract")
                checks.append((case, kind, row["removed"], row["added"]))
        self.assertCountEqual(checks, [("amo", "model", 1, 0), ("amo", "tryAtEachStep", 6, 0),
                                      ("amo", "golf", 0, 0), ("binomial", "golf", 0, 0),
                                      ("resolution", "model", 1, 0)])

    def test_frozen_cases_and_manual_terms(self):
        self.assertEqual(set(ORDER), {"GRH", *GROUPS.values()})
        old_owners = {v["repo"].split("/")[0] for key in ("development", "held_out", "exploratory", "follow_up")
                      for v in COHORT[key].values() if "repo" in v}
        fresh = COHORT["transfer"]
        owners = {v["repo"].split("/")[0] for v in fresh.values()}
        self.assertEqual(len(owners), 3)
        self.assertFalse(owners & old_owners)
        manual = read(HERE / "transfer-refactors.json")
        self.assertEqual(manual.keys(), fresh.keys())
        self.assertTrue(all(1 <= len(terms) <= 2 for terms in manual.values()))
        # Restore the exact frozen combined file at db919e6 without a Git checkout.
        merged = ((HERE / "refactors.json").read_text().rstrip()[:-1].rstrip() + ",\n" +
                  json.dumps(manual, indent=2, ensure_ascii=False)[2:] + "\n")
        self.assertEqual(byte_digest(merged.encode()),
                         "cb1a6e7e4e7ec6d8139b1041a908e870a84331dcda5ae92f749165fa4f999e0f")

    def test_all_comparisons_and_consumers(self):
        for case, inputs in COHORT["transfer"].items():
            with self.subTest(case=case):
                name = "proofspeed-" + case + ".json"
                base = ROOT / "results/transfer" / name
                layout = ROOT / "results/transfer-layout" / name
                records = list(normal(base)) + list(normal(layout))
                self.assertEqual(len(records), 5)
                self.assertEqual({r["method"] for r in records},
                                 {"ProofSpeed", "Layout only", "Same-model refactor", "tryAtEachStep", "GRH layout tools"})
                for path in (base, layout):
                    body = read(path)["data"]
                    self.assertEqual(body["environment"]["input"], inputs)
                    self.assertEqual(body["environment"]["commit"], "db919e640e4c466e39f5146968f3ab7906111619")
                    for packet in body["blocks"].values():
                        self.assertEqual(digest(packet["measurements"]), packet["sha256"])
                measured = read(base)["data"]
                self.assertEqual(measured["package_check"]["import"]["exit_code"], 0)
                self.assertTrue(measured["package_check"]["axioms"])
                self.assertEqual(measured["decision"]["output_sha256"], inputs["sha256"])
                self.assertFalse(measured["decision"]["accepted"])
                self.assertTrue((HERE / "consumers" / (case + ".lean")).is_file())
                for record in records:
                    self.assertEqual(record["group"], "Transfer study")
                    if record["status"] in ("Checked", "Original retained"):
                        for metric in ("kernel", "lean", "lean4lean", "nanoda", "export", "lean_rss",
                                       "lean4lean_rss", "nanoda_rss"):
                            self.assertEqual(len(record["A"][metric]), 5)
                            if record["status"] == "Checked":
                                self.assertEqual(len(record["B"][metric]), 5)
