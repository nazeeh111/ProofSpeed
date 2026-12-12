"""Exercise the paired checker transport with actual 794-module records."""
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
import unittest

from bench import checker_pairs as pairs
from bench.graph import BASE, check_link
from bench.receipts import notice
from proofspeed_cli.run import Rejected, read


def report(n):
    return read(BASE / (str(n) + ".json"))


class PairedChecker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use fixed real readings as transport fixtures only. No timing
        # inference is made by repeating these rows in the unit test.
        inputs = [report(48970688867), report(48970686313)]
        values = {s: {r["module"]: r for p in row["partitions"] for r in p["processes"]}
                  for s, row in zip(pairs.SIDES, inputs, strict=True)}
        inventory = report(48965626960)
        base = {k: inventory[k] for k in ("protocol", "recipe", "edition", "local_rebuild", "build_run",
                                         "objects", "probe_sha256")}
        base.update(binary_sha256=inputs[0]["binary_sha256"], threads=1, page_cache="uncontrolled")
        cls.parts = []
        for part in range(pairs.PARTS):
            rounds = []
            modules = pairs.names(base["edition"], part)
            for i in range(pairs.ROUNDS):
                rounds.append([[{"side": s, **values[s][m]} for s in pairs.order(part, j, i)]
                               for j, m in enumerate(modules)])
            cls.parts.append({**base, "worker": {"part": part, "host": {}, "rounds": rounds}})
        cls.merged = pairs.join(cls.parts)

    def test_exact_transport(self):
        check_link(self.merged, BASE)
        for result in self.merged["checker_pairs"]:
            self.assertEqual(result["modules"], 794)
            self.assertEqual(result["declarations"], 51751)
        for part in self.parts:
            data = {}
            for i, (label, body) in enumerate(pairs.pages(part)):
                self.assertLess(i, 30)
                stream = io.StringIO()
                with redirect_stdout(stream):
                    notice(label, body)
                data[label] = json.loads(stream.getvalue().split("::", 2)[2])
            self.assertEqual(pairs.restore(data), part)
            data["round.0.0"][0][0][1] += 1
            with self.assertRaises(Rejected):
                pairs.restore(data)

    def test_mixed_worker_or_binary(self):
        with self.assertRaises(Rejected):
            pairs.join(self.parts[:-1])
        with self.assertRaises(Rejected):
            pairs.join(self.parts[:-1] + [{**self.parts[-1], "binary_sha256": "0"*64}])

    def test_reject_missing_or_invalid_data(self):
        obj = deepcopy(self.merged)
        readings = obj["workers"][0]["rounds"][1]
        readings[0].reverse()
        with self.assertRaisesRegex(Rejected, "order"):
            check_link(obj, BASE)
        readings[0].reverse()
        readings[0][0]["declarations"] -= 1
        with self.assertRaisesRegex(Rejected, "partial module"):
            check_link(obj, BASE)
        readings[0][0]["declarations"] += 1
        obj["checker_pairs"][1]["wall_ns"] += 1
        with self.assertRaisesRegex(Rejected, "totals"):
            check_link(obj, BASE)

    def test_consistent_regression(self):
        rows = deepcopy(self.merged["checker_pairs"])
        for row in rows:
            row.update(wall_ns=1_000_000_000, peak_rss_bytes=200 << 20)
        self.assertEqual(pairs.slowdowns({"checker_pairs": rows}), [])
        for row in rows[1::2]:
            row["wall_ns"] += 20_000_000
        self.assertTrue(pairs.slowdowns({"checker_pairs": rows}))
        self.assertTrue(pairs.slowdowns({"checker_pairs": rows[:-1]}))

    def test_reporting_subtotal(self):
        from bench.project_tables import checker_tables
        from bench.projects import checker_observation
        from bench.report import values
        record = {**self.merged, "source_run": "fixture"}
        group = {"build": report(record["build_run"]), "checker_pairs": record}
        self.assertIn("794", "\n".join(checker_tables([group])))
        for side in pairs.SIDES:
            result = values(*checker_observation(record, side))
            self.assertEqual(len(result["lean4lean_files"]), 3)
            self.assertEqual(len(result["lean4lean_files_rss"]), 3)
            self.assertGreater(min(result["lean4lean_changed"]), 0)
            self.assertLess(max(result["lean4lean_changed"]), min(result["lean4lean_files"]))
