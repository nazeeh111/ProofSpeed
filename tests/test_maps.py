"""The public evidence must bind every declaration, including rejected trials."""
from copy import deepcopy
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from bench import maps
from bench.projects import term_sizes
from proofspeed_cli.run import Rejected, digest
from proofspeed_cli.tree import counts


class MapArchive(unittest.TestCase):
    def setUp(self):
        self.rows = {"Main": [{"name": "result", "kind": "theorem", "kernel_replayed": True,
                               "original_value_nodes": 31, "value_nodes": 29, "changed": True,
                               "axioms": [], "original_axioms": ["propext"]}]}
        self.raw = json.dumps(self.rows).encode()
        inventory = {"counts": counts(self.rows), "map_sha256": digest(self.raw)}
        self.parts = {
            "graph": {"tree": {"modules": [{"module": "Main", "count": 1}]}},
            "effects": {"edition": "grh", "recipe": "grh-pullbacks", "source_run": "4",
                        "build_run": "2", "inventory": inventory},
            "interfaces": {"reference_run": "1", "build_run": "2", "source_run": "3",
                           "interfaces": {"changes": {"Main": {"changed": ["result"]}}}}}
        self.runs = {"2": self.parts}

    def test_both_inventory_sources(self):
        self.assertEqual(term_sizes(self.runs),
                         {"1": {"value_nodes": 31, "theorem_nodes": 31},
                          "2": {"value_nodes": 29, "theorem_nodes": 29}})
        self.assertEqual(maps.index(self.runs)["grh-pullbacks"]["original_run"], "1")
        variant = deepcopy(self.parts)
        variant["library"] = rec = variant.pop("effects")
        rec.update(build_run="5", recipe="grh-lift", source_run="7", library=rec.pop("inventory"))
        variant["interfaces"].update(build_run="5", source_run="6")
        self.runs["5"] = variant
        self.assertEqual(set(maps.index(self.runs)), {"grh-lift", "grh-pullbacks"})
        self.assertEqual(term_sizes(self.runs)["5"]["theorem_nodes"], 29)
        rec["library"]["counts"]["original_theorem_nodes"] = 100
        with self.assertRaisesRegex(Rejected, "inconsistent expression counts"):
            term_sizes(self.runs)

    def test_reject_unreported_change_even_with_matching_checksum(self):
        info = maps.index(self.runs)["grh-pullbacks"]
        self.parts["interfaces"]["interfaces"]["changes"] = {}
        with self.assertRaisesRegex(Rejected, "changed proof list"):
            maps.check_map(self.raw, info, self.parts)

    def test_axiom_drift_even_with_matching_checksum(self):
        info = maps.index(self.runs)["grh-pullbacks"]
        self.rows["Main"][0]["axioms"] = ["Classical.choice"]
        raw = json.dumps(self.rows).encode()
        with self.assertRaisesRegex(Rejected, "axiom allowance"):
            maps.check_map(raw, {**info, "sha256": digest(raw)}, self.parts)

    def test_offline_archive_is_deterministic_and_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / "grh-pullbacks.json"
            source.write_bytes(self.raw)
            a, b = folder / "a.tar.gz", folder / "b.tar.gz"
            maps.bundle(folder, a, self.runs)
            maps.bundle(folder, b, self.runs)
            maps.verify(a, self.runs)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            with self.assertRaisesRegex(Rejected, "unmatched declaration map index"):
                maps.verify(b, {})
            source.write_bytes(self.raw + b" ")
            with self.assertRaisesRegex(Rejected, "digest mismatch"):
                maps.bundle(folder, folder / "bad.tar.gz", self.runs)
            with tarfile.open(b, "w:gz") as tar:
                data = json.dumps(maps.index(self.runs)).encode()
                info = tarfile.TarInfo(maps.PREFIX + "index.json")
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
            with self.assertRaisesRegex(Rejected, "incomplete"):
                maps.verify(b, self.runs)
            with tarfile.open(b, "w:gz") as tar:
                extra = tarfile.TarInfo("ProofSpeed/maps/unexpected")
                extra.size = 1
                tar.addfile(extra, io.BytesIO(b"x"))
            with self.assertRaisesRegex(Rejected, "archive member"):
                maps.verify(b, self.runs)
