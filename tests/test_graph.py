"""Bind public receipts to the actual pinned GRH source inventory."""
from copy import deepcopy
import json
import unittest

from bench.geometry.rebuild import check_distribution, footer
from proofspeed_cli.run import digest
from bench.graph import BASE, FIELDS, check_link, expected, pages, restore, tracked, verify_graph
from bench.whole import PIN, plan
from proofspeed_cli.run import Rejected, read


def fixture(edition, case):
    _, base, rest = plan(edition)
    sources = expected(edition, case)
    # Synthetic costs exercise message transport, never benchmark evidence.
    rows = [dict(module=name, source_sha256=sources[name], count=130, replayed=129,
                 replay_commands=120, kernel_ns=12_345_678_901, kernel_allocations=123_456_789)
            for name in base + rest]
    totals = {key: sum(row[key] for row in rows) for key in FIELDS}
    return {"edition": edition, "recipe": case, "upstream": PIN["rev"],
            "tree": {"modules": rows, "root": "Main", "axioms": [], "closure_count": 500000,
                     "used_by": {key: PIN["roots"] for key in tracked(edition)}, **totals},
            "process": {"exit_code": 0, "peak_rss_bytes": 12345, "wall_ns": totals["kernel_ns"] + 12}}


class Tree(unittest.TestCase):
    def test_notice_changes_no_measured_byte(self):
        data = b"theorem foo : True := True.intro\n"
        for name in ["grh-pullbacks", "grh-ext", "grh-compact-ext"]:
            released = data + footer(name)
            check_distribution(name, released, digest(data))
            with self.assertRaises(Rejected):
                check_distribution(name, released + b" ", digest(data))
            with self.assertRaises(Rejected):
                check_distribution(name, b"--" + released, digest(data))
            if name.endswith("-ext"):
                with self.assertRaises(Rejected):
                    check_distribution(name, data, digest(data))

    def test_transport(self):
        for ed, case in [("grh", "grh-pullbacks"), ("grh-compact", "original")]:
            graph = fixture(ed, case)
            parts = pages(graph)
            self.assertLessEqual(len(parts), 20)
            for value in parts.values():
                self.assertLess(len(json.dumps(value, separators=(",", ":")).encode()), 4000)
            self.assertEqual(restore(parts), graph)
            parts["rows.0"][1][-1] += 1
            with self.assertRaises(Rejected):
                restore(parts)

    def test_scope(self):
        graph = fixture("grh-compact", "grh-compact-pullbacks")
        verify_graph(graph)
        for key in ("changed", "missing", "duplicate", "axioms", "timing", "root"):
            bad = deepcopy(graph)
            tree = bad["tree"]
            if key == "changed":
                tree["modules"][0]["source_sha256"] = "1" * 64
            elif key == "missing":
                tree["modules"].pop(0)
            elif key == "duplicate":
                tree["modules"][1] = tree["modules"][0]
            elif key == "axioms":
                tree["axioms"] = ["sorryAx"]
            elif key == "timing":
                tree["kernel_ns"] -= 1
            else:
                tree["used_by"][next(iter(tree["used_by"]))] = ["inventedRoot"]
            with self.subTest(kind=key), self.assertRaises(Rejected):
                verify_graph(bad)

    def test_published_results(self):
        for file in BASE.glob("*.json"):
            data = read(file)
            self.assertEqual(data["source_run"], file.stem)
            check_link(data, BASE)
