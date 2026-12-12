import tempfile
import unittest
from pathlib import Path

from proofspeed_cli.check import regression, validate_log
from proofspeed_cli.optimize import Edit, apply, compact
from proofspeed_cli.package import rollback
from proofspeed_cli.plan import isolate
from proofspeed_cli.search import identify
from proofspeed_cli.project import Project, module_path
from proofspeed_cli.run import Rejected, digest, save


def row(ns, work, wall=100000000, rss=50000000):
    return {"lean": {"kernel_ns": ns, "kernel_allocations": work, "wall_ns": wall,
                     "peak_rss_bytes": rss}}


class Guards(unittest.TestCase):
    def test_performance(self):
        self.assertEqual(regression([row(300, 600)], [row(180, 260)]), [])
        for bad in [row(340, 260), row(290, 260), row(100, 700),
                    row(100, 300, wall=180000000), row(100, 300, rss=80000000)]:
            self.assertTrue(regression([row(300, 600)], [bad]))

    def test_every_pair_veto(self):
        baseline = [row(300, 600, wall=1_000_000_000, rss=200_000_000) for _ in range(3)]
        trial = [row(180, 260, wall=1_020_000_000, rss=203_000_000) for _ in range(3)]
        self.assertEqual(regression(baseline, trial),
                         ["lean wall time regressed in every pair", "lean peak RSS regressed in every pair"])
        trial[0] = row(180, 260, wall=1_000_000_000, rss=200_000_000)
        self.assertFalse(regression(baseline, trial))
        small = [row(180, 260, wall=1_009_999_999, rss=202_000_000) for _ in range(3)]
        self.assertFalse(regression(baseline, small))

    def test_zero_status_needs_receipt(self):
        for log in ["", "checked 0 declarations", "checked 1 declarations\nlean4lean found a problem in T"]:
            with self.assertRaises(Rejected):
                validate_log("lean4lean", log)
        self.assertEqual(validate_log("nanoda", "Checked 3 declarations with no errors"), 3)

    def test_no_path_escape(self):
        for bad in ["", "/tmp/X", "..", "T...x", "_ok/Hidden", "a.b;echo"]:
            with self.assertRaises(Rejected):
                module_path(bad)

    def test_edits_use_bytes(self):
        data = "theorem α : True := by trivial".encode()
        s = data.index(b"by")
        edit = Edit("α", s, len(data), "True.intro", "test", "")
        self.assertEqual(apply(data, [edit]), data[:s] + b"True.intro")
        with self.assertRaises(Rejected):
            apply(data, [edit, edit])

    def test_certificates(self):
        self.assertIsNone(compact("7 = 8", "rfl"))
        self.assertIsNone(compact("(List.range 7).length = 8", "by decide"))
        self.assertEqual(compact("(List.range 7).length = 7", "by decide")[0], "lemma")
        self.assertEqual(compact("3 + 4 = 7", "by omega")[0], "decide")

    def test_overlay_keeps_sibling_imports_but_never_old_target(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp).resolve()
            old = root / ".lake/build/lib/lean/Lib/Data"
            old.mkdir(parents=True)
            (old / "Base.olean").write_bytes(b"import")
            (old / "Target.olean").write_bytes(b"original")
            (old / "Target.olean.private").write_bytes(b"original")
            (old.parent / "Math").mkdir()
            (root / "stage/Lib/Data").mkdir(parents=True)
            project = object.__new__(Project)
            project.path, project.rel = root, Path("Lib/Data/Target")
            project.link_imports(root / "stage")
            self.assertEqual((root / "stage/Lib/Data/Base.olean").read_bytes(), b"import")
            self.assertTrue((root / "stage/Lib/Math").is_dir())
            self.assertEqual(list((root / "stage/Lib/Data").glob("Target.*")), [])

    def test_partial_fallback_checks_union(self):
        inputs = [Edit(s, i, i + 1, s, "test", "") for i, s in enumerate("abcd")]
        tested = []

        def check(edits, n):
            names = "".join(e.name for e in edits)
            tested.append(names)
            if "c" in names or ("b" in names and "d" in names):
                raise Rejected("contract", "invalid proof")
            return names

        accepted, result, meta = isolate(inputs, check)
        self.assertEqual(result, "ab")
        self.assertEqual([e.name for e in accepted], ["a", "b"])
        self.assertIn("abd", tested)
        self.assertEqual([e["name"] for e in meta["rejected"]], ["c", "d"])

    def test_last_trial_and_replay(self):
        self.assertEqual(identify("X0_0\nX0_1\nX1_0", "X"), {0: 1, 1: 0})
        with self.assertRaises(Rejected):
            isolate([Edit("x", 0, 1, "", "", "")],
                    lambda *_: (_ for _ in ()).throw(Rejected("pin", "changed")))

    def test_rollback_is_guarded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            state = root / "proofspeed"
            state.mkdir()
            (state / "original.txt").write_bytes(b"before")
            save(state / "state.json", {"schema": 1, "file": "Demo.lean", "module": "Demo",
                                      "original": digest(b"before"), "emitted": digest(b"after")})
            file = root / "Demo.lean"
            file.write_bytes(b"later edit")
            with self.assertRaises(Rejected):
                rollback(root)
            self.assertEqual(file.read_bytes(), b"later edit")
            file.write_bytes(b"after")
            self.assertTrue(rollback(root))
            self.assertFalse(rollback(root))
            self.assertEqual(file.read_bytes(), b"before")


if __name__ == "__main__":
    unittest.main()
