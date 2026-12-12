"""Full library maps must keep generated names scoped to their modules."""
from copy import deepcopy
from pathlib import Path
import unittest

from bench.bundles import client, combine, counts
from bench.checkpoint import trace_hash
from bench.graph import BASE
from proofspeed_cli.run import Rejected, digest, read


class FullLibrary(unittest.TestCase):
    def test_moved_trace(self):
        rel = Path("src/A/B.lean")
        item = ["/original/grh/src/A/B.lean", "1234"]
        self.assertEqual(trace_hash({"inputs": [item]}, rel, "grh"), "1234")
        for inputs in [[], [item, item], [["/x/grh/src/B.lean", "1234"]],
                       [["/prior/../grh/src/A/B.lean", "1234"]], [["/x/compact/src/A/B.lean", "1234"]]]:
            with self.assertRaises(Rejected):
                trace_hash({"inputs": inputs}, rel, "grh")

    def test_catalog_and_controls(self):
        decl = {"name": "shared", "kind": "theorem", "universes": ["u"], "type_hash": "1",
                "type_nodes": 4, "value_hash": "5", "value_nodes": 83, "kernel_replayed": True,
                "private": False, "internal": False, "axioms": ["propext"]}
        old = {"A": [dict(decl)], "B": [dict(decl)]}
        new = deepcopy(old)
        new["A"][0].update(axioms=[], value_hash="8", value_nodes=24)
        changes = {"A": {"changed": ["shared"]}}
        result = combine(old, new, changes)
        self.assertTrue(result["A"][0]["changed"])
        self.assertFalse(result["B"][0]["changed"])
        self.assertEqual(counts(result)["theorem_nodes"], 107)
        self.assertEqual(counts(result)["axioms_removed"], 1)
        with self.assertRaises(Rejected):
            combine(old, new, {})
        for field, bad in [("axioms", ["Classical.choice"]), ("universes", ["v"]),
                           ("type_hash", "9"), ("name", "other"), ("kind", "definition")]:
            changed = deepcopy(new)
            changed["A"][0][field] = bad
            with self.subTest(field), self.assertRaises(Rejected):
                combine(old, changed, changes)

    def test_client_matches_built_consumers(self):
        for run in (48955618747, 48956660623):
            doc = read(BASE / f"{run}.json")
            self.assertEqual(doc["main"]["source_sha256"], digest(client().encode()))

    def test_checkpoint_detects_object_part_changes(self):
        import tempfile
        from bench.checkpoint import object_manifest
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            folder = root / ".lake/build/lib/lean"
            folder.mkdir(parents=True)
            (folder / "M.olean").write_bytes(b"main")
            old = object_manifest(root, ["M"])
            for suffix in [".server", ".private", ""]:
                path = folder / ("M.olean" + suffix)
                path.write_bytes(b"other")
                now = object_manifest(root, ["M"])
                self.assertNotEqual(old["parts_sha256"], now["parts_sha256"])
                old = now
