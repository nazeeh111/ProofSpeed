"""Source-level explanations must remain tied to the measured bytes."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from proofspeed_cli.compiler import inspect_source
from proofspeed_cli.inspect import explanations, measurements_text, provenance
from proofspeed_cli.run import Rejected, digest


class Explain(unittest.TestCase):
    def test_incompatible_probe(self):
        project = Mock()
        project.source_profile.return_value = ({"spans": []}, {})
        with self.assertRaisesRegex(Rejected, "lake build proofspeedProbe"):
            inspect_source(project, Mock())
        project.profile.assert_not_called()

    def test_counts_and_ownership(self):
        blob = "theorem α : True := by trivial".encode()
        row = {"name": "α", "kind": "theorem", "value_nodes": 10, "local_dependencies": ["generated"],
               "axioms": [], "diagnostic": {"allocations": 20, "unfolds": 0, "reductions": []},
               "span": {"line": 1, "body_start": blob.index(b"by"), "body_end": len(blob)}}
        helper = {**row, "name": "generated", "owners": ["α"], "owner_lines": [1], "span": None,
                  "diagnostic": {"allocations": 32, "unfolds": 4,
                                 "reductions": [{"constant": "Nat.mul", "count": 3}]}}
        data = {"module": "Example", "source": {"sha256": digest(blob)},
                "profile": {"count": 2, "closure_count": 80, "kernel_ns": 20, "import_ns": 1,
                            "read_ns": 2, "declarations": [row, helper]}}
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            source = Path(folder) / "Example.lean"
            source.write_bytes(blob)
            text = explanations(data, name="α", source=source)
            for fragment in ["by trivial", "75.0%", "Generated helper used by α", "Nat.mul", "L1"]:
                self.assertIn(fragment, text)
            source.write_bytes(b"other")
            with self.assertRaisesRegex(Rejected, "source digest"):
                explanations(data, source=source)
        with self.assertRaisesRegex(Rejected, "unknown declaration"):
            explanations(data, name="missing")
        with self.assertRaisesRegex(Rejected, "candidate"):
            explanations(data, part="candidate")

    def test_definition_line_is_not_a_proof_span(self):
        blob = "-- rationale\ndef β (n : Nat) := n + 1\n".encode()
        row = {"name": "β", "kind": "definition", "value_nodes": 11,
               "definition_location": {"name": "β", "line": 2, "column": 4}, "span": None,
               "local_dependencies": [], "axioms": [],
               "diagnostic": {"allocations": 10, "unfolds": 0, "reductions": []}}
        data = {"module": "Test", "source": {"sha256": digest(blob)},
                "profile": {"count": 1, "closure_count": 22, "kernel_ns": 1, "import_ns": 1,
                            "read_ns": 1, "declarations": [row]}}
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            source = Path(folder) / "Test.lean"
            source.write_bytes(blob)
            text = explanations(data, name="β", source=source)
            self.assertIn("β  L2", text)
            self.assertIn("def β (n : Nat)", text)
            self.assertNotIn("rationale", text)
            row["definition_location"]["line"] = 0
            with self.assertRaisesRegex(Rejected, "location"):
                explanations(data, name="β", source=source)

    def test_generated_names_use_only_recorded_edges(self):
        def make(name, deps=(), line=None):
            loc = {"line": line, "name": name} if line else None
            return dict(name=name, local_dependencies=list(deps), statement_location=loc,
                        span=None, owners=[], axioms=[], value_nodes=4, diagnostic=None)

        items = [make("Recursive", ["ProofPart"], 4), make("Other", ["ProofPart"], 12),
                 make("ProofPart", ["ProofPart", "Arbitrary._proof_1"]),
                 make("Arbitrary._proof_1", ["ProofPart", "Base"]), make("Base", [], 2),
                 make("Arbitrary", [], 7), make("top", ["Recursive"], 18)]
        rows = {r["name"]: r for r in items}
        links = provenance(rows, items)
        self.assertNotIn("Recursive", links)
        self.assertEqual(links["Arbitrary._proof_1"]["callers"],
                         [{"name": "Other", "line": 12, "distance": 2},
                          {"name": "Recursive", "line": 4, "distance": 2}])
        self.assertEqual(links["Arbitrary._proof_1"]["uses"], [{"name": "Base", "line": 2, "distance": 1}])
        data = {"module": "Test", "profile": {"count": len(items), "closure_count": 22, "kernel_ns": 1,
                                             "import_ns": 1, "read_ns": 1, "declarations": items}}
        text = explanations(data, name="Arbitrary._proof_1")
        self.assertIn("Used from  Recursive  L4  (2 edges)", text)
        self.assertIn("Depends on  Base  L2  (direct)", text)
        self.assertNotIn("L7", text)
        self.assertNotIn("L18", text)
        self.assertTrue(all(row["span"] is None and not row["owners"] for row in items))

    def test_measurement_units(self):
        costs = {"peak_rss_bytes": 2 << 20, "wall_ns": 2_000_000}
        row = {k: costs for k in ("lean", "nanoda", "export")}
        data = {"checkers": {"nanoda": "binary hash"}, "roots": ["thm"], "samples": [row]}
        text = measurements_text(data)
        self.assertIn("2.00 MiB", text)
        self.assertIn("2.000 ms wall", text)


if __name__ == "__main__":
    unittest.main()
