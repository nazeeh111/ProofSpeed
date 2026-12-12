"""Resolve the specific job that actually produced each set of measurements."""
import unittest
from unittest.mock import patch

from bench.collect import executed_jobs


class JobHistory(unittest.TestCase):
    original = dict(run_id=11, workflow_name="Experiment", name="part-1", head_sha="a"*40,
                    runner_id=45, started_at="start", completed_at="end", status="completed",
                    conclusion="success", run_attempt=1, id=501)
    copied = dict(original, run_attempt=2, id=502)

    def read(self, newest, history):
        replies = [{"total_count": len(rows), "jobs": rows} for rows in (newest, history)]
        with patch("bench.collect.api", side_effect=replies):
            return executed_jobs(11)

    def test_preserve_only_the_same_execution(self):
        other = dict(self.original, name="part-0", id=503, conclusion="failure")
        retried = dict(other, id=504, conclusion="success", run_attempt=2, started_at="later")
        result = self.read([retried, self.copied], [other, self.original, self.copied, retried])
        self.assertEqual(result, [retried, self.original])
        for key in ("started_at", "completed_at", "workflow_name", "runner_id", "name",
                    "run_id", "head_sha", "status", "conclusion"):
            with self.subTest(key):
                wrong = {**self.original, key: "different"}
                self.assertEqual(self.read([self.copied], [wrong, self.copied]), [self.copied])

    def test_ignore_no_failed_or_missing_attempt(self):
        failed = dict(self.copied, conclusion="failure")
        self.assertEqual(self.read([failed], [self.original, failed]), [failed])
        with self.assertRaises(ValueError):
            self.read([self.copied], [self.original])
        with self.assertRaises(ValueError):
            self.read([dict(self.copied, status="in_progress")], [])
