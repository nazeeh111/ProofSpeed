"""Simulate the transport with the real 803-module inventory, never as timing evidence."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from unittest import TestCase

from bench import checker_pairs as pairs, checker_split as split
from bench.graph import BASE, check_link
from bench.projects import checker_observation
from bench.receipts import notice
from proofspeed_cli.run import Rejected, read


class SplitPairTests(TestCase):
    @classmethod
    def setUpClass(cls):
        assembly = read(BASE / "48965626689.json")
        fields = ("protocol", "recipe", "edition", "local_rebuild", "build_run", "objects", "probe_sha256")
        base = {k: assembly[k] for k in fields}
        base.update(threads=1, page_cache="uncontrolled", dedicated_module=split.MODULE,
                    binary_sha256="a"*64, commit="b"*40, source_run="12345678901")
        counts = {}
        for side in pairs.SIDES:
            graph = read(BASE / (base["protocol"][side]["graph_run"] + ".json"))
            counts[side] = {r["module"]: r["replay_commands"] for r in graph["tree"]["modules"]}

        def pair(name, part, j, i):
            return [dict(side=s, module=name, declarations=counts[s][name], wall_ns=10000000000,
                         peak_rss_bytes=12000000000, user_ns=9000000000, system_ns=1000000000, exit_code=0)
                    for s in pairs.order(part, j, i)]

        host = dict(machine="x86_64", cpu_count=4, system="Linux")
        cls.fragments = []
        for p in range(4):
            positions = pairs.positions("grh", p, split.MODULE)
            rounds = [[pair(m, p, j, i) for j, m in positions] for i in range(3)]
            cls.fragments.append({**base, "worker": {"part": p, "host": host, "rounds": rounds}})
        part, index = split.position("grh")
        for i in range(3):
            data = {"part": 4+i, "pair": pair(split.MODULE, part, index, i),
                    "host": {**host, "swap_bytes": 1 << 35, "zram_bytes": 1 << 34}, "timeout_seconds": split.LIMIT}
            cls.fragments.append({**base, "worker": data})

    def test_round_trip(self):
        workers = []
        for item in self.fragments:
            readings = {}
            for n, (key, payload) in enumerate(pairs.pages(item)):
                self.assertLess(n, 30)
                stream = StringIO()
                with redirect_stdout(stream):
                    notice(key, payload)
                readings[key] = json.loads(stream.getvalue().split("::", 2)[2])
            workers.append(pairs.restore(readings))
            self.assertEqual(workers[-1], item)
        record = pairs.join(workers)
        check_link(record, BASE)
        self.assertEqual([r["modules"] for r in record["checker_pairs"]], [803]*6)
        self.assertNotIn("checker_partial", record)
        self.assertFalse(pairs.slowdowns(record))
        self.assertEqual(len(workers[2]["worker"]["rounds"][0]), 200)
        record["dedicated_jobs"][0]["pair"] = deepcopy(record["dedicated_jobs"][0]["pair"])
        record["dedicated_jobs"][0]["pair"][0]["wall_ns"] += 1
        with self.assertRaisesRegex(Rejected, "dedicated process"):
            check_link(record, BASE)

    def test_timeout_is_a_veto(self):
        workers = deepcopy(self.fragments)
        sample = workers[-1]["worker"]["pair"][0]
        sample.pop("declarations")
        sample.update(wall_ns=split.LIMIT*10**9, exit_code=-9, stop="timeout")
        record = pairs.join(workers)
        check_link(record, BASE)
        self.assertNotIn("checker_pairs", record)
        self.assertTrue(pairs.slowdowns(record))
        from bench.project_tables import checker_tables
        from bench.fullcheck import selection
        from bench.projects import project_runs
        inputs = project_runs()
        case = inputs[record["build_run"]]
        case.pop("checker_pairs", None)
        case["checker_partial"] = record
        accepted, vetoes = selection(inputs)
        self.assertNotIn("grh-full.tar.gz", accepted)
        self.assertEqual(vetoes["grh-full.tar.gz"]["incomplete_checker_run"], record["source_run"])
        text = "\n".join(checker_tables([case]))
        for label in ("incomplete", "802", "timeout", "cannot approve"):
            self.assertIn(label, text)
        self.assertEqual(checker_observation(record, "rewrite")[0]["module_count"], 802)
        record["checker_pairs"] = record["checker_partial"]
        with self.assertRaises(Rejected):
            check_link(record, BASE)
        del record["checker_pairs"]
        sample["wall_ns"] = 1
        with self.assertRaisesRegex(Rejected, "checker stop"):
            check_link(record, BASE)

    def test_lost_worker_is_not_a_result(self):
        with self.assertRaises(Rejected):
            pairs.join(self.fragments[:-1])
        duplicate = self.fragments[:-1] + self.fragments[-2:-1]
        with self.assertRaises(Rejected):
            pairs.join(duplicate)
        bad = deepcopy(self.fragments)
        bad[4]["worker"]["pair"].reverse()
        with self.assertRaisesRegex(Rejected, "pair order"):
            check_link(pairs.join(bad), BASE)
