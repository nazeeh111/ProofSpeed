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
