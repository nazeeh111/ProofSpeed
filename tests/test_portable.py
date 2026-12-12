"""The two compiler releases may elaborate the same tactic with different dependencies."""
import unittest

from bench.cases import CASES
from bench.portable import anchor_axioms
from proofspeed_cli.run import Rejected


class SourcePort(unittest.TestCase):
    def test_per_release_allowance(self):
        module = CASES["raft"]["module"]
        name = module + ".ICE4_gap_false"
        roots = {"axioms": {name: ["propext"]}, "declarations": {
            module: [{"name": name, "original_axioms": ["propext"], "axioms": ["propext"]}]}}
        self.assertEqual(anchor_axioms("raft", "4.35.0", roots)["before"], ["propext"])
        with self.assertRaisesRegex(Rejected, "distributed library"):
            anchor_axioms("raft", "4.36.0", roots)
        roots["axioms"][name].append("Quot.sound")
        roots["declarations"][module][0]["axioms"].append("Quot.sound")
        with self.assertRaisesRegex(Rejected, "unexpected axiom"):
            anchor_axioms("raft", "4.35.0", roots)
