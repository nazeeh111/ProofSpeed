"""Exercise balanced graph measurements with the recorded readable builds."""
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
import unittest

from bench.graph import BASE, check_link
from bench.paired import ORDER, emit, protocol, restore, summarize, validate
from proofspeed_cli.run import Rejected, read


class ProjectPairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def receipt(run):
            return read(BASE / f"{run}.json")
        cls.a = {"build": receipt(48951708709), "graph": receipt(48956984652)}
        cls.b = {"build": receipt(48951713929), "graph": receipt(48956989280),
                 "interfaces": receipt(48955910290)}
        settings = protocol(cls.a, cls.b)
        sample = {side: summarize(d["graph"], side, settings) for side, d in
                  [("original", cls.a), ("rewrite", cls.b)]}
        cls.data = {"protocol": settings, "pairs": [deepcopy(sample[s]) for s in ORDER],
                    "build_run": settings["rewrite"]["run"], "edition": settings["edition"],
                    "recipe": settings["recipe"], "probe_sha256": "a"*64, "local_rebuild": False,
                    "cache": cls.a["graph"]["cache"], "lean": "4.35.0"}

    def test_receipt(self):
        check_link(self.data, BASE)
        stream = io.StringIO()
        with redirect_stdout(stream):
            emit(self.data)
        messages = {}
        for line in stream.getvalue().splitlines():
            title, raw = line.removeprefix("::notice title=ProofSpeed ").split("::", 1)
            messages[title] = json.loads(raw)
        self.assertLessEqual(len(messages), 10)
        self.assertEqual(restore(messages), self.data)
        messages["reading.0"]["kernel_ns"] += 55
        with self.assertRaises(Rejected):
            restore(messages)

    def test_reject_unbalanced_or_unrelated_samples(self):
        for issue in ["drop", "order", "scope", "modules", "subtotal", "identity", "rss", "exit", "work"]:
            data = deepcopy(self.data)
            nums = data["pairs"][0]
            if issue == "drop":
                data["pairs"].pop()
            elif issue == "order":
                data["pairs"].reverse()
                data["pairs"][0], data["pairs"][1] = data["pairs"][1], data["pairs"][0]
            elif issue == "scope":
                nums["scope_sha256"] = "0"*64
            elif issue == "modules":
                nums["focus"].popitem()
            elif issue == "subtotal":
                next(iter(nums["focus"].values()))["kernel_ns"] = nums["kernel_ns"] + 1
            elif issue == "identity":
                data["protocol"]["rewrite"]["run"] = "0"
            elif issue == "rss":
                nums["process"]["peak_rss_bytes"] = 0
            elif issue == "exit":
                nums["process"]["exit_code"] = 1
            else:
                nums["kernel_allocations"] -= 1
            with self.subTest(issue), self.assertRaises(Rejected):
                validate(data, self.a, self.b)

    def test_diagnostic_transport_and_repeat(self):
        from bench.effects import pages, restore
        from bench.graph import expected
        details = {k: v for k, v in self.data.items() if k != "pairs"}
        changes = self.b["interfaces"]["interfaces"]["changes"]
        details["effects"] = {}
        for side, case in (("original", self.a), ("rewrite", self.b)):
            sources = expected("grh", case["build"]["recipe"])
            rows = {}
            for name, diff in changes.items():
                rows[name] = {"module": name, "source_sha256": sources[name], "checked": diff["checked"],
                              "repeat": {"changed": [], "checked": diff["checked"]},
                              "compile": {"exit_code": 0, "wall_ns": 20, "peak_rss_bytes": 42},
                              "frontend": {"load_ns": 1, "elaboration_ns": 10},
                              "proofs": [{"name": n, "direct": [], "allocations": 37, "value_nodes": 6,
                                          "unfolds": 5, "top": [["Eq.mp", 3]], "axioms": []}
                                         for n in diff["changed"]]}
            details["effects"][side] = rows
        check_link(details, BASE)
        packets = pages(details)
        self.assertLessEqual(len(packets), 20)
        self.assertEqual(restore(packets), details)
        packets["rewrite.0"]["repeat"]["changed"].append("changedAfterBuild")
        with self.assertRaises(Rejected):
            restore(packets)
        with self.assertRaises(Rejected):
            check_link(details, BASE)

    def test_reported_subtotals(self):
        from bench.projects import paired_observation
        from bench.report import values
        for side, case in (("original", self.a), ("rewrite", self.b)):
            rows = values(*paired_observation(case, self.data, side))
            self.assertEqual(len(rows["kernel"]), 4)
            self.assertEqual(len(rows["lean_rss"]), 4)
            self.assertNotIn("exported", rows)
            self.assertNotIn("nanoda", rows)
            modules = case["graph"]["tree"]["modules"]
            focus = self.data["protocol"]["focus"]
            for key, label in [("kernel_ns", "changed_kernel"), ("kernel_allocations", "changed_alloc")]:
                total = sum(r[key] for r in modules if r["module"] in focus)
                self.assertEqual(rows[label], [total] * 4)

    def test_full_library_veto(self):
        from bench.paired import slowdowns
        self.assertEqual(slowdowns(self.data), [])
        for case in ["time", "rss", "allocations", "wall", "short", "failed"]:
            data = deepcopy(self.data)
            if case == "short":
                data["pairs"].pop()
            for row in data["pairs"]:
                if row["side"] != "rewrite":
                    continue
                ref = data["pairs"][0]
                if case == "time":
                    row["kernel_ns"] = int(ref["kernel_ns"] * 1.04)
                elif case == "rss":
                    row["process"]["peak_rss_bytes"] = int(ref["process"]["peak_rss_bytes"] * 1.06)
                elif case == "allocations":
                    row["kernel_allocations"] = ref["kernel_allocations"]
                elif case == "wall":
                    row["process"]["wall_ns"] = int(ref["process"]["wall_ns"] * 1.02)
                elif case == "failed":
                    row["process"]["exit_code"] = 1
            self.assertTrue(slowdowns(data), case)

    def test_independent_pairs(self):
        from bench import export_pairs
        a = {**self.a, "nanoda": read(BASE / "48955913224.json")}
        b = {**self.b, "nanoda": read(BASE / "48955838938.json")}
        reports = {"original": a["nanoda"], "rewrite": b["nanoda"]}
        rows = [{"side": side, "nanoda_run": reports[side]["source_run"],
                 "result": deepcopy(reports[side]["result"])} for side in export_pairs.SEQUENCE]
        obj = {**{k: v for k, v in self.data.items() if k != "pairs"}, "export_pairs": rows,
               "binary_sha256": a["nanoda"]["binary_sha256"], "threads": 1, "page_cache": "uncontrolled"}
        check_link(obj, BASE)
        export_pairs.validate(obj, a, b)
        texts = io.StringIO()
        with redirect_stdout(texts):
            export_pairs.emit(obj)
        messages = {}
        for line in texts.getvalue().splitlines():
            title, raw = line.removeprefix("::notice title=ProofSpeed ").split("::", 1)
            messages[title] = json.loads(raw)
        self.assertEqual(export_pairs.restore(messages), obj)
        self.assertFalse(export_pairs.slowdowns(obj))
        for r in obj["export_pairs"]:
            if r["side"] == "rewrite":
                r["result"]["nanoda"]["wall_ns"] *= 2
        self.assertTrue(export_pairs.slowdowns(obj))
        rows[1]["result"]["export"]["sha256"] = "f"*64
        with self.assertRaises(Rejected):
            export_pairs.validate(obj, a, b)
