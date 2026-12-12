"""Resuming a survey must not reuse damaged measurements."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from proofspeed_cli.compiler import profile
from proofspeed_cli.run import Rejected, read, save


class ProfileCache(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        (root / ".work").mkdir(exist_ok=True)
        folder = tempfile.TemporaryDirectory(dir=root / ".work", ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)
        self.inputs = {"trace": "trace", "objects": ["part"]}
        self.path = self.work / "profiles" / "key.json"
        self.project = SimpleNamespace(
            module="Bench.Counts", version="4.36.0", pin_hashes={},
            file=root / "examples/Triangles/Bench/Counts.lean",
            fingerprint=lambda: ("key", self.inputs), cached_olean="original", probe="probe",
            json=Mock(return_value=({"changed": []}, {})),
            compile=Mock(return_value=SimpleNamespace(olean="trial")))
        inspector = patch("proofspeed_cli.compiler.inspect_source",
                          return_value={"profile": {"kernel_ns": 721, "decl": "α"}})
        inspector.start()
        self.addCleanup(inspector.stop)

    def test_corruption_is_a_miss(self):
        first, hit = profile(self.project, self.work)
        self.assertFalse(hit)
        self.assertEqual(profile(self.project, self.work), (first, True))
        valid = read(self.path)
        for bad in (None, first, ["not a profile"],
                    {**valid, "profile": {"kernel_ns": -1}},
                    {**valid, "inputs": {"trace": "wrong"}}):
            with self.subTest(bad=bad):
                save(self.path, bad)
                self.assertEqual(profile(self.project, self.work), (first, False))
                self.assertEqual(read(self.path), valid)
        self.path.write_bytes(self.path.read_bytes()[:12])
        self.assertEqual(profile(self.project, self.work), (first, False))
        self.assertEqual(profile(self.project, self.work, fresh=True), (first, False))
        self.assertEqual(profile(self.project, self.work), (first, True))
        self.assertEqual(self.project.compile.call_count, 8)

    def test_missing_inputs_disable_reuse(self):
        profile(self.project, self.work)
        self.inputs["trace"] = None
        for _ in range(2):
            self.assertFalse(profile(self.project, self.work)[1])

    def test_refuse_profile_symlink(self):
        self.path.parent.mkdir()
        self.path.symlink_to(self.project.file)
        with self.assertRaisesRegex(Rejected, "symbolic link"):
            profile(self.project, self.work)

    def test_definition_diagnostics_have_their_own_checkpoint(self):
        default, _ = profile(self.project, self.work)
        extended, reused = profile(self.project, self.work, definitions=True)
        self.assertFalse(reused)
        self.assertTrue(extended["inputs"]["definitions"])
        self.assertNotIn("definitions", default["inputs"])
        self.assertEqual(profile(self.project, self.work), (default, True))
        self.assertEqual(profile(self.project, self.work, definitions=True), (extended, True))
        self.assertEqual(self.project.compile.call_count, 2)
