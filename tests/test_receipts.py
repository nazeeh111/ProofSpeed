"""Receipt invariants, with intentionally malformed and incomplete reports."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace

from proofspeed_cli.check import check_changed_export, independent, lean4lean_count, nanoda_receipt, required_checkers, verify_export
from proofspeed_cli.project import PINS, path_entry
from proofspeed_cli.run import Rejected


class Synthetic:
    version = "4.36.0"
    module = "Challenge"
    bin = Path("tools")
    count = 1

    def run(self, stage, argv, **opts):
        if stage == "export":
            data = [{"meta": {"format": {"version": "3.1.0"}, "lean": {
                "version": self.version, "githash": PINS[self.version]}}}]
            for i, name in enumerate(["first", "second"], 1):
                data += [{"in": i, "str": {"pre": 0, "str": name}},
                         {"thm": {"name": i, "type": 1, "value": 2}}]
            opts["output"].write_text("".join(json.dumps(v, separators=(",", ":")) + "\n" for v in data))
            return "", {}
        return f"Checked {self.count} declarations with no errors", {}


class Receipts(unittest.TestCase):
    def test_module_counts_must_cover_replay_commands(self):
        # A module may have nine roots but eighteen replay operations. An
        # inductive generates additional constructor and recursor constants.
        for info, n in [({"replay_commands": 18}, 9), ({"replay_commands": 384}, 386), ({}, 18)]:
            with self.assertRaisesRegex(Rejected, "lean4lean"):
                lean4lean_count(f"checked {n} declarations", info)
        self.assertEqual(lean4lean_count("checked 384 declarations",
                          {"replay_commands": 384, "replayed": 386}), 384)

    def test_export_checker_is_mandatory_with_only_module_checker(self):
        self.assertEqual(required_checkers(["lean4lean"]), ["lean4lean", "leanchecker"])
        self.assertEqual(required_checkers(["nanoda"]), ["nanoda"])
        with self.assertRaisesRegex(Rejected, "independent"):
            required_checkers(["leanchecker"])

    def test_axiom_receipt_must_match_the_export(self):
        metadata = {"declaration_count": 7, "axioms": ["Quot.sound", "propext"]}
        declarations = "axiom propext {a b : Prop} : _\naxiom Quot.sound.{u} {_ : Sort u} : _\n"
        log = declarations + "Checked 7 declarations with no errors\n"
        self.assertEqual(nanoda_receipt(log, metadata)["axioms"], metadata["axioms"])
        for bad in [log + "1 pretty printer errors\n",
                    log + "Checked 8 declarations with no errors\n",
                    log + "Checked 7 declarations with failures\n",
                    log.replace("propext", "newAxiom"),
                    log.replace("Checked 7", "Checked 6"),
                    log.replace("errors", "errors, skipping exported but unpermitted axioms"),
                    log.replace("errors", "typechecker errors, 1 pretty printer errors")]:
            with self.assertRaisesRegex(Rejected, "nanoda"):
                nanoda_receipt(bad, metadata)

    def test_malformed_export_is_a_rejection(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            path = Path(tmp) / "closure"
            for text in ["", "{", "[]", '{"meta":null}', '{"meta":{"lean":{}}}']:
                path.write_text(text)
                with self.assertRaisesRegex(Rejected, "export"):
                    verify_export(path, ["first"], "4.36.0")

    def test_checker_count_must_cover_export(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            build = SimpleNamespace(home=Path(tmp), env={})
            project = Synthetic()
            for n in [1, 3]:
                project.count = n
                with self.assertRaisesRegex(Rejected, "nanoda"):
                    independent(project, build, ["first", "second"], {"nanoda": "checker"})
            project.count = 2
            receipt = independent(project, build, ["first", "second"], {"nanoda": "checker"})
            self.assertEqual(receipt["export"]["declaration_count"], receipt["nanoda"]["declarations"])

    def test_no_acceptance_for_identical_rooted_exports(self):
        samples = {"original": [{"export": {"sha256": "same"}}],
                   "candidate": [{"export": {"sha256": "same"}}]}
        with self.assertRaisesRegex(Rejected, "identical"):
            check_changed_export(samples)

    def test_separator_would_change_lean_path(self):
        with self.assertRaisesRegex(Rejected, "separator"):
            path_entry(Path("cache:trial"))


if __name__ == "__main__":
    unittest.main()
