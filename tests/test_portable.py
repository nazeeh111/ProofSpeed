"""The two compiler releases may elaborate the same tactic with different dependencies."""
import unittest

from bench.cases import CASES, ROOT
from bench.portable import anchor_axioms, validate_ports
from proofspeed_cli.run import Rejected, read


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


    def test_recorded_platforms(self):
        data = read(ROOT / "results/toolchains.json")
        validate_ports(data)
        data["jobs"]["macos-15 / 4.35.0"]["proofs"]["raft"]["export_sha256"] = "a"*64
        with self.assertRaisesRegex(Rejected, "across platforms"):
            validate_ports(data)
        del data["jobs"]["macos-15 / 4.35.0"]
        with self.assertRaisesRegex(Rejected, "missing toolchain"):
            validate_ports(data)
