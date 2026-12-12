"""Isolate failing tactic instrumentation without accepting its output."""
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest

from proofspeed_cli.optimize import Edit
from proofspeed_cli.run import Rejected
from proofspeed_cli.search import discover


class Discovery(unittest.TestCase):
    def run_batches(self, reject, limit=7):
        source = b"abcdef"
        edits = [Edit("t", i, i + 1, str(i), "trial", "") for i in range(len(source))]
        def run(stage, args):
            text = args[-1].read_text()
            code = reject(text)
            if code:
                raise Rejected(stage, "instrumentation failed", {"exit_code": code})
            return "\n".join("trial" + c + "_1" for c in text if c.isdigit()), {"exit_code": 0}
        project = SimpleNamespace(rel=Path("Target"), bin=Path("bin"), args=[], flags=[], run=run)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            return discover(project, source, Path(t), edits, "trial", limit)

    def test_split_recovers_passing_subsets(self):
        winners, meta = self.run_batches(lambda text: int("4" in text))
        self.assertEqual(set(winners), {0, 1, 2, 3, 5})
        self.assertEqual(meta["completed_sites"], 5)
        self.assertEqual(meta["failure"], "partial_search")
        self.assertEqual(len(meta["attempts"]), 7)

    def test_single_batch_when_successful(self):
        winners, meta = self.run_batches(lambda _: 0)
        self.assertEqual(len(winners), 6)
        self.assertNotIn("failure", meta)
        self.assertEqual(meta["process"]["exit_code"], 0)

    def test_stop_on_kill_or_limit(self):
        _, meta = self.run_batches(lambda _: -9)
        self.assertEqual(meta["failure"], "search")
        self.assertEqual(meta["process"]["exit_code"], -9)
        winners, meta = self.run_batches(lambda _: 1, limit=3)
        self.assertFalse(winners)
        self.assertEqual(len(meta["attempts"]), 3)
