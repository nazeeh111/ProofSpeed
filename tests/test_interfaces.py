from copy import deepcopy
import unittest
from unittest.mock import patch

from bench.collect import digest
from bench.geometry.rebuild import recipe
from bench.interfaces import emit, restore, validate
from bench.whole import PIN, STATEMENTS, TARGET, plan
from proofspeed_cli.run import Rejected, sha


class Interfaces(unittest.TestCase):
    def setUp(self):
        ed, case = "grh", "grh-pullbacks"
        files, base, rest = plan(ed)
        process = {"exit_code": 0, "wall_ns": 100, "peak_rss_bytes": 1000}
        old = {"edition": ed, "recipe": "original", "upstream": PIN["rev"], "source_run": "1",
               "contract": {"theorems": STATEMENTS, "main_sha256": files["Main"]["sha256"],
                            "statements_sha256": files["Statements"]["sha256"]},
               "complete": True, "total": len(files), "built": len(files), "base": len(base),
               "target": TARGET[ed], "transformation": None, "downstream_including_target": len(rest),
               "state_sha256": "a"*64, "main": {"source_sha256": "b"*64, "consumer": process,
               "lean": {**process, "replay_commands": 5}, "lean4lean": {**process, "declarations": 5},
               "axioms": {n: ["propext"] for n in STATEMENTS}}}
        path, decision, _, _ = recipe(case)
        verdict = decision["data"]["decision"]
        new = {**deepcopy(old), "recipe": case, "source_run": "2", "state_sha256": "c"*64,
               "transformation": {"module": TARGET[ed], "receipt_sha256": sha(path),
                                  "source_sha256": verdict["output_sha256"]}}
        rows = [1] * len(files)
        rows[sorted(files).index(TARGET[ed])] = verdict["contract"]["checked"]
        result = {"counts": rows, "checked": sum(rows), "ordered_modules_sha256": digest(sorted(files)),
                  "changes": {TARGET[ed]: {**verdict["contract"], "replayed": True}}}
        self.data = {"interfaces": result, "reference_run": "1", "build_run": "2", "edition": ed,
                     "reference_state_sha256": "a"*64, "build_state_sha256": "c"*64, "recipe": case}
        self.old, self.new = old, new

    def test_complete(self):
        validate(self.data, self.old, self.new)
        pages = {}
        with patch("bench.interfaces.notice", side_effect=lambda key, value: pages.update({key: value})):
            emit(self.data)
        self.assertEqual(restore(pages), self.data)
        pages["counts.0"][0] += 1
        with self.assertRaises(Rejected):
            restore(pages)

    def test_reject(self):
        for which in ("extra_axiom", "unreplayed", "missing", "statements", "unbound"):
            data, new = deepcopy(self.data), deepcopy(self.new)
            if which == "extra_axiom":
                new["main"]["axioms"]["riemannHypothesis"].append("Quot.sound")
            elif which == "unreplayed":
                data["interfaces"]["changes"][TARGET["grh"]]["replayed"] = False
            elif which == "missing":
                data["interfaces"]["counts"].pop()
            elif which == "statements":
                new["contract"]["statements_sha256"] = "7" * 64
            else:
                new["state_sha256"] = "9" * 64
            with self.subTest(kind=which), self.assertRaises(Rejected):
                validate(data, self.old, new)
