"""Reject missing, substituted and internally inconsistent graph replay receipts."""
from copy import deepcopy
import unittest

from bench.kernels import local_receipt, validate
from bench.whole import PIN, STATEMENTS, TARGET, plan
from proofspeed_cli.check import FOUNDATIONS
from proofspeed_cli.run import Rejected


class KernelReports(unittest.TestCase):
    def test_module_names_and_counts(self):
        text = ("replaying Package\nreplaying Package.One\n"
                "adding defnDecl f\nadding thmDecl t\nchecked 2 declarations\n")
        modules = ["Package", "Package.One"]
        self.assertEqual(local_receipt(text, modules, 2)["declarations"], 2)
        for bad in [text.replace("Package.One", "Package"), text.replace("Package.One", "Package.Two"),
                    text.replace("adding defnDecl f\n", ""), text.replace("checked 2", "checked 1"),
                    text + "lean4lean found a problem in Package\n"]:
            with self.assertRaises(Rejected):
                local_receipt(bad, modules, 2)

    def test_full_root_export(self):
        ed = "grh"
        files, base, rest = plan(ed)
        process = {"exit_code": 0, "wall_ns": 100, "peak_rss_bytes": 1000}
        state = {"upstream": PIN["rev"], "edition": ed, "target": TARGET[ed], "total": len(files),
                 "base": len(base), "downstream_including_target": len(rest), "recipe": "original",
                 "complete": True, "built": len(files), "source_run": "123", "state_sha256": "a"*64,
                 "transformation": None, "contract": {"theorems": STATEMENTS,
                     "statements_sha256": files["Statements"]["sha256"], "main_sha256": files["Main"]["sha256"]},
                 "main": {"consumer": process, "axioms": {n: FOUNDATIONS for n in STATEMENTS},
                          "lean": {**process, "replay_commands": 5}, "lean4lean": {**process, "declarations": 5}}}
        record = {"edition": ed, "recipe": "original", "kernel": "nanoda", "build_run": "123",
                  "upstream": PIN["rev"], "build_state_sha256": "a"*64, "binary_sha256": "b"*64,
                  "result": {"export": {**process, "roots": PIN["roots"], "axioms": FOUNDATIONS,
                                "declaration_count": 25, "theorem_count": 9, "bytes": 300, "sha256": "c"*64},
                             "nanoda": {**process, "accepted": True, "axioms": FOUNDATIONS,
                                        "declarations": 25, "pretty_printer_errors": 0}}}
        validate(record, state, None)
        for field, value in [("declarations", 5), ("accepted", False), ("exit_code", 1),
                             ("pretty_printer_errors", 1), ("axioms", [])]:
            damaged = deepcopy(record)
            damaged["result"]["nanoda"][field] = value
            with self.assertRaises(Rejected):
                validate(damaged, state, None)
        record["result"]["export"]["roots"] = PIN["roots"][:-1]
        with self.assertRaises(Rejected):
            validate(record, state, None)


class Lean4LeanPrefixes(unittest.TestCase):
    def test_matching_prefixes_are_disjoint(self):
        from proofspeed_cli.tree import checker_groups
        names = ["Foo.Bar.Leaf", "Foo.Barn", "Main", "Foo.Bar", "Other.A", "Other.B"]
        rows = [{"module": n} for n in names]
        groups = checker_groups(rows)
        self.assertEqual(set(groups), {"Foo.Bar", "Foo.Barn", "Main", "Other.A", "Other.B"})
        self.assertEqual([x["module"] for x in groups["Foo.Bar"]], ["Foo.Bar.Leaf", "Foo.Bar"])
        self.assertCountEqual([r["module"] for g in groups.values() for r in g], names)
        with self.assertRaises(Rejected):
            checker_groups(rows + rows[:1])


class ProcessSeries(unittest.TestCase):
    def test_exact_partition_and_peaks(self):
        for total in [2, 4]:
            with self.subTest(workers=total):
                self.check_partition(total)

    def check_partition(self, total):
        import json
        from bench.graph import BASE
        from bench.module_checks import assignment, join, pages, restore, validate as verify_series
        from proofspeed_cli.run import read
        # Synthetic measurements on a real module and declaration inventory.
        graph = read(BASE / "48956984652.json")
        commands = {r["module"]: r["replay_commands"] for r in graph["tree"]["modules"]}
        pieces = []
        for part in range(total):
            names = assignment("grh", part, total)
            rows = [{"module": n, "declarations": commands[n], "wall_ns": 92202315678,
                     "peak_rss_bytes": 15506445252 + i, "user_ns": 84133473321,
                     "system_ns": 1700550000, "exit_code": 0} for i, n in enumerate(names)]
            piece = {"part": part, "kernel": "lean4lean", "scope": "per-module", "job": f"part-{part}",
                     "processes": rows, "host": {}, "edition": "grh", "binary_sha256": "a"*64}
            if total == 4:
                piece["partition_count"] = total
            packets = pages(piece)
            self.assertLessEqual(len(packets) + (5 if total == 4 else 0), 10)
            for data in packets.values():
                self.assertLess(len(json.dumps(data, separators=(",", ":")).encode()), 4000)
            self.assertEqual(restore(packets), piece)
            packets["processes.0"][0][1] += 55
            with self.assertRaises(Rejected):
                restore(packets)
            pieces.append(piece)
        complete = join(pieces)
        verify_series(complete, graph)
        self.assertEqual(complete["result"]["peak_rss_bytes"], 15506445252 + (802 // total))
        self.assertEqual(complete["result"]["wall_ns"], 92202315678 * 803)
        with self.assertRaises(Rejected):
            join(pieces[:1])
        for k in ["declarations", "exit_code", "peak_rss_bytes"]:
            bad = deepcopy(pieces)
            bad[0]["processes"][0][k] = 1 if k == "exit_code" else 0
            with self.assertRaises(Rejected):
                verify_series(join(bad), graph)
        bad = deepcopy(pieces)
        bad[1]["processes"][0]["module"] = bad[0]["processes"][0]["module"]
        with self.assertRaises(Rejected):
            verify_series(join(bad), graph)
        pieces[1]["binary_sha256"] = "b"*64
        with self.assertRaises(Rejected):
            join(pieces)
