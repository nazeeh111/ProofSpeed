"""Validate the cross-project verification receipt format against actual build and install records."""

from copy import deepcopy
from unittest import TestCase

from bench.distribution import (
    FOLDER,
    PIN,
    change_set,
    released_checks,
    resolve,
    validate,
)
from bench.fullcheck import selection
from bench.projects import project_runs
from bench.receipts import notice
from proofspeed_cli.run import Rejected, read


class ArchiveCheck(TestCase):
    def test_release_matches_the_complete_and_partial_checker_runs(self):
        runs = project_runs()
        complete, held = selection(runs)
        self.assertEqual(set(held), {"grh-full.tar.gz"})
        self.assertEqual(
            held["grh-full.tar.gz"]["incomplete_checker_run"], "49012683659"
        )
        name = "grh-compact-full.tar.gz"
        checks = released_checks(complete, runs)
        self.assertEqual(set(checks), {name})
        self.assertEqual(checks[name]["source_run"], "49029923438")
        self.assertEqual(checks[name]["counts"]["modules"], 794)
        self.assertEqual(checks[name]["closure"]["declarations"], 209640)
        with self.assertRaisesRegex(Rejected, "different complete archive"):
            released_checks({"grh-full.tar.gz": complete[name]}, runs)
        changed = deepcopy(complete)
        changed[name]["installation"]["archive_sha256"] = "0" * 64
        with self.assertRaisesRegex(Rejected, "unmatched source installation"):
            released_checks(changed, runs)

    def test_bind_the_check_to_both_inputs(self):
        from contextlib import redirect_stdout
        from io import StringIO

        catalog = project_runs()
        for ed in ("grh", "grh-compact"):
            parts = resolve(ed, catalog)
            record = parts["library"]
            original = record["protocol"]["original"]
            assembly = read(FOLDER / (ed + ".json"))
            costs = assembly["graph"]
            measured = assembly["independent"]
            graph = {
                **costs["process"],
                "consumer_ns": 1,
                "kernel_ns": costs["kernel_ns"],
            }
            # Shape fixture only. No times in this test are published.
            trial = {
                "edition": ed,
                "lean": PIN["lean"],
                "original_run": original["run"],
                "state_sha256": original["state_sha256"],
                "objects": record["objects"]["original"],
                "library_run": record["source_run"],
                "archive_sha256": assembly["archive_sha256"],
                "map_checked": True,
                "counts": assembly["counts"],
                "axioms": parts["build"]["main"]["axioms"],
                "consumer_sha256": record["library"]["client_sha256"],
                "changes": change_set(parts["interfaces"]["interfaces"]["changes"]),
                "graphs": {"original": graph, "candidate": graph},
                "checkers": {"nanoda": "f" * 64},
                "closure": {
                    **measured["nanoda"],
                    **measured["export"],
                    "roots": sorted(PIN["roots"]),
                },
            }
            validate(trial, parts, assembly)
            with redirect_stdout(StringIO()):
                notice("distribution", {"record": trial, "digest": "0" * 64})
            for key, value in (
                ("map_checked", False),
                ("original_run", "1"),
                ("axioms", {}),
                ("changes", "x"),
                ("state_sha256", "fake"),
                ("counts", {}),
                ("checkers", {}),
                ("archive_sha256", "incorrect"),
            ):
                with self.subTest(ed=ed, key=key), self.assertRaises(Rejected):
                    validate({**trial, key: value}, parts, assembly)
            bad = deepcopy(trial)
            bad["closure"]["roots"].pop()
            with self.assertRaises(Rejected):
                validate(bad, parts, assembly)
