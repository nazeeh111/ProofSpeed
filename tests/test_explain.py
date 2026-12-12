"""Source-level explanations must remain tied to the measured bytes."""
import tempfile
import unittest
from pathlib import Path
from proofspeed_cli.inspect import explanations, measurements_text
from proofspeed_cli.run import Rejected, digest


class Explain(unittest.TestCase):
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

    def test_measurement_units(self):
        costs = {"peak_rss_bytes": 2 << 20, "wall_ns": 2_000_000}
        row = {k: costs for k in ("lean", "nanoda", "export")}
        data = {"checkers": {"nanoda": "binary hash"}, "roots": ["thm"], "samples": [row]}
        text = measurements_text(data)
        self.assertIn("2.00 MiB", text)
        self.assertIn("2.000 ms wall", text)


if __name__ == "__main__":
    unittest.main()
