"""Fail closed on a good proof backed by an invalid or incomplete timing claim."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bench.collect import digest
from bench.evidence import accepted, distribution
from proofspeed_cli.__main__ import main
from proofspeed_cli.check import regression
from proofspeed_cli.compiler import publish
from proofspeed_cli.run import Rejected, read, write_report

ROOT = Path(__file__).resolve().parents[1]


class Release(unittest.TestCase):
    def test_report_code_must_match_trusted_source_before_execution(self):
        import tarfile
        from bench.release import arc_name, reproduce_reports
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            with tarfile.open(out / arc_name("evidence"), "w:gz") as archive:
                data = b"# unrelated report code"
                item = tarfile.TarInfo("ProofSpeed/bench/report.py")
                item.size = len(data)
                archive.addfile(item, io.BytesIO(data))
            with patch("bench.release.subprocess.run") as run, self.assertRaisesRegex(
                    ValueError, "evidence differs from the trusted source"):
                reproduce_reports(out)
            run.assert_not_called()

    def test_cited_decisions(self):
        for case in ["counts", "raft"]:
            distribution(case, ROOT / "checked" / case.capitalize())

    def test_adverse_receipts_with_valid_digests(self):
        doc = read(ROOT / "results/validation/proofspeed-raft.json")["data"]
        accepted(doc, 5, clean_printer=True)
        for mutation in ("reject", "empty", "missing", "checker", "rss", "order", "same", "regression"):
            bad = deepcopy(doc)
            rows = bad["blocks"]["candidate"]["measurements"]
            if mutation == "reject":
                bad["decision"]["accepted"] = False
            elif mutation == "empty":
                rows.clear()
            elif mutation == "missing":
                for b in bad["blocks"].values():
                    for r in b["measurements"]:
                        del r["lean"]
            elif mutation == "checker":
                rows[1]["nanoda"]["accepted"] = False
            elif mutation == "rss":
                del rows[0]["export"]["peak_rss_bytes"]
            elif mutation == "order":
                rows.reverse()
            elif mutation == "same":
                for r in rows:
                    r["export"]["sha256"] = bad["blocks"]["original"]["measurements"][0]["export"]["sha256"]
            elif mutation == "regression":
                for r in rows:
                    r["lean"]["kernel_ns"] *= 4
            for b in bad["blocks"].values():
                b["sha256"] = digest(b["measurements"])
            with self.subTest(mutation=mutation), self.assertRaises(Rejected):
                accepted(bad, 5, clean_printer=True)
        self.assertTrue(regression([{}], [{}]))

    def test_output_cannot_replace_input(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
            root = Path(temp)
            for filename, text in [("Original.lean", "theorem t : True := trivial"),
                                   ("Package/Source.lean", "theorem t : True := True.intro"),
                                   ("Package/proofspeed/state.json", '{"module":"T"}')]:
                target = root / filename
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text)
                for command in ["profile", "verify", "survey", "replay-tree", "verify-tree"]:
                    args = [command, str(root), "T"] + ([str(root / "Package")] if command in ("verify", "verify-tree") else [])
                    with patch("proofspeed_cli.__main__.Project") as project, redirect_stderr(io.StringIO()):
                        self.assertEqual(main([*args, "--json", str(target)]), 1)
                        project.assert_not_called()
                    self.assertEqual(target.read_text(), text)
            report = root / "report.json"
            write_report(report, "profile", {"n": 1})
            write_report(report, "profile", {"n": 2})
            self.assertEqual(read(report)["n"], 2)
            source = root / "input-map.json"
            write_report(source, "verify-tree", {"declarations": {}})
            with patch("proofspeed_cli.__main__.Project") as project, redirect_stderr(io.StringIO()):
                self.assertEqual(main(["verify-tree", str(root), "T", str(root / "Package"),
                                       "--json", str(source), "--map", str(source)]), 1)
                project.assert_not_called()
            with self.assertRaises(Rejected):
                write_report(report, "verify", {})

    def test_failure_never_commits_an_accepted_journal(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            journal = Path(tmp) / "run.json"
            report = {"module": "M", "accepted": True, "reasons": [], "edits": [],
                      "contract": {"changed": []},
                      "candidate": {"profile": {"declarations": []}},
                      "original": {"profile": {"declarations": []}}}
            stages = []
            def fail(*args):
                state = read(journal)
                self.assertFalse(state["accepted"])
                stages.append(state["publication"])
                raise Rejected("package", "staging failed")
            with patch("proofspeed_cli.compiler.emit", side_effect=fail), redirect_stdout(io.StringIO()):
                with self.assertRaises(Rejected):
                    publish(None, report, b"before", b"after", None, None, None, None, journal)
            self.assertEqual(stages, ["staging", "fallback"])
            self.assertFalse(read(journal)["accepted"])
            self.assertEqual(read(journal)["publication"], "failed")
