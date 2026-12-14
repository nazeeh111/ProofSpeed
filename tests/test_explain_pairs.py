"""A recorded proof comparison is distinct from compiler or checker execution."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from proofspeed_cli.__main__ import main
from proofspeed_cli.compiler import profile_digest
from proofspeed_cli.inspect import compare_declarations, comparison_text, explanations
from proofspeed_cli.run import Rejected, digest, read


CHECKED = Path(__file__).resolve().parents[1] / "checked"
REPORT = CHECKED / "Raft/proofspeed/report.json"
ORIGINAL = REPORT.with_name("original.txt")
CANDIDATE = CHECKED / "Raft/FVSquad/IsContinuousEnts.lean"
THEOREM = "FVSquad.IsContinuousEnts.ICE4_gap_false"
HELPER = THEOREM + "._proof_1_2"


class Comparisons(unittest.TestCase):
    def test_generated_helper_and_its_caller_are_distinct(self):
        report = read(REPORT)
        original = deepcopy(report)
        caller, helper = compare_declarations(report, THEOREM)
        self.assertEqual([caller["name"], helper["name"]], [THEOREM, HELPER])
        self.assertFalse(caller["changed"])
        self.assertTrue(helper["changed"])
        text = comparison_text(report, name=THEOREM, source=ORIGINAL, candidate_source=CANDIDATE)
        self.assertEqual(report, original)
        for fragment in ("omega", "as_aux_lemma", "42 → 42", "903 → 3", "402 → 46",
                         "26,286 → 456", "propext, Quot.sound → none", "outside timed replay",
                         "match 5,064 bytes before the 154-byte release notice"):
            self.assertIn(fragment, text)

    def test_all_published_declarations_including_unmeasured_ones(self):
        for project in ("Counts", "Raft"):
            root = CHECKED / project
            data = read(root / "proofspeed/report.json")
            for item in data["declarations"]:
                with self.subTest(project=project, declaration=item["name"]):
                    text = comparison_text(data, name=item["name"], source=root / "proofspeed/original.txt",
                                           candidate_source=root / (data["module"].replace(".", "/") + ".lean"))
                    self.assertIn(item["name"], text)
                    if item["kind"] == "definition":
                        self.assertIn("unmeasured", text)

    def test_conflicting_profiles_and_maps_fail(self):
        for case in ("duplicate", "count", "identity", "version", "changes", "map", "owner", "totals", "bool"):
            data = read(REPORT)
            candidate = data["candidate"]["profile"]
            rows = candidate["declarations"]
            helper = next(row for row in rows if row["name"] == HELPER)
            if case == "duplicate":
                rows.append(helper)
                candidate["count"] += 1
            elif case == "count":
                candidate["count"] -= 1
            elif case == "identity":
                helper["type_hash"] = "other"
            elif case == "version":
                candidate["lean_commit"] = "other"
            elif case == "changes":
                data["contract"]["changed"].append("unknown")
            elif case == "map":
                data["declarations"].pop()
            elif case == "owner":
                helper["owners"] = []
            elif case == "totals":
                helper["diagnostic"]["allocations"] += 1
            else:
                helper["diagnostic"]["unfolds"] = True
            with self.subTest(case=case), self.assertRaises(Rejected):
                compare_declarations(data, THEOREM)

    def test_measured_prefix_and_release_notice_must_match_reapplied_edits(self):
        report = read(REPORT)
        evidence = report["performance_evidence"]
        evidence["release_notice_bytes"] -= 1
        with self.assertRaisesRegex(Rejected, "reproduce the candidate"):
            comparison_text(report, name=THEOREM, source=ORIGINAL, candidate_source=CANDIDATE)
        evidence["release_notice_bytes"] += 1
        report["edits"][0]["replacement"] += " "
        with self.assertRaisesRegex(Rejected, "measured source"):
            comparison_text(report, name=THEOREM, source=ORIGINAL, candidate_source=CANDIDATE)

    def test_checked_snapshot_checkpoint_and_source_ranges(self):
        original = ORIGINAL.read_bytes()
        path = Mock()
        path.read_bytes.side_effect = [original, original.replace(b"omega", b"rfl  ")]
        report = read(REPORT)
        data = {"module": report["module"], **report["original"]}
        data["checkpoint_sha256"] = profile_digest(data)
        text = explanations(data, name=THEOREM, source=path)
        path.read_bytes.assert_called_once_with()
        self.assertIn("\n    omega", text)
        self.assertNotIn("\n    rfl", text)
        rows = data["profile"]["declarations"]
        span = next(r["span"] for r in rows if r["name"] == THEOREM)
        span["body_end"] = len(original) + 1
        with self.assertRaisesRegex(Rejected, "checksum"):
            explanations(data, name=THEOREM, source=ORIGINAL)
        del data["checkpoint_sha256"]
        with self.assertRaisesRegex(Rejected, "source span"):
            explanations(data, name=THEOREM, source=ORIGINAL)

    def test_cli_refuses_unpaired_sources_and_unaccepted_reports(self):
        for options in ([], ["--name", THEOREM, "--source", str(ORIGINAL)],
                        ["--name", THEOREM, "--source", str(ORIGINAL), "--candidate-source", str(ORIGINAL)]):
            with self.subTest(options=options), redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                self.assertEqual(main(["explain", str(REPORT), "--compare", *options]), 1)
                self.assertFalse(out.getvalue())
                self.assertIn("proofspeed:", err.getvalue())
        report = read(REPORT)
        report["accepted"] = False
        with self.assertRaisesRegex(Rejected, "accepted"):
            compare_declarations(report, THEOREM)
        self.assertIn(HELPER, explanations(report, part="candidate", name=THEOREM))

    def test_truncated_or_mislabelled_tactics_refuse_before_any_output(self):
        for case in ("truncated", "relocated", "misnamed", "short_token", "wrong_owner", "partial_edit"):
            data = read(REPORT)
            original = data["original"]
            row = next(d for d in original["profile"]["declarations"] if d["name"] == THEOREM)
            span = row["span"]
            simp, omega = span["tactics"]
            if case == "truncated":
                span["body_end"] = simp["end"]
            elif case == "relocated":
                omega["start"] = simp["start"]
            elif case == "misnamed":
                omega["tactic"] = "simp"
            elif case == "short_token":
                omega["end"] -= 1
            elif case == "wrong_owner":
                data["edits"][0]["name"] = THEOREM.replace("ICE4_gap", "ICE5_overlap")
            else:
                data["edits"][0]["start"] += 1
            recorded = next(d for d in data["declarations"] if d["name"] == THEOREM)
            recorded["source"] = deepcopy(span)
            for pair in (False, True):
                if not pair and case in ("wrong_owner", "partial_edit"):
                    continue
                report = data if pair else {"module": data["module"], **original}
                options = ["--compare", "--candidate-source", str(CANDIDATE)] if pair else []
                with self.subTest(case=case, pair=pair), patch(
                    "proofspeed_cli.__main__.read", return_value=report
                ), redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                    code = main(["explain", str(REPORT), "--name", THEOREM,
                                 "--source", str(ORIGINAL), *options])
                    self.assertEqual(code, 1)
                    self.assertFalse(out.getvalue())
                    self.assertRegex(err.getvalue(), "tactic|edit")

    def test_generated_helper_keeps_its_source_owner_on_both_sides(self):
        data = read(REPORT)
        text = comparison_text(data, name=HELPER, source=ORIGINAL, candidate_source=CANDIDATE)
        for side in ("Original", "Candidate"):
            self.assertIn(f"{side} source owners  {THEOREM}", text)
        changed = next(row for row in data["declarations"] if row["name"] == HELPER)
        changed["rule"] = "share"
        with self.assertRaisesRegex(Rejected, "rule"):
            compare_declarations(data, THEOREM)

    def test_multibyte_header_tactic_and_long_named_proof(self):
        text = ("theorem α : (by decide : 1 = 1) = rfl := by\n  -- " + "β" * 330 + "\n  simp").encode()
        header, body, simp = text.index(b"decide"), text.rindex(b"by"), text.rindex(b"simp")
        row = dict(name="α", local_dependencies=[], axioms=[], diagnostic=None, value_nodes=2,
                   span={"line": 1, "start": 0, "body_start": body, "body_end": len(text),
                         "tactics": [{"tactic": "decide", "start": header, "end": header+6},
                                     {"tactic": "simp", "start": simp, "end": len(text)}]})
        profile = dict(module="Example", profile=dict(count=1, closure_count=2, declarations=[row],
                                                       import_ns=0, read_ns=0, kernel_ns=0),
                       source={"sha256": digest(text)})
        source = Mock()
        source.read_bytes.return_value = text
        shown = explanations(profile, name="α", source=source)
        self.assertIn("Header tactics  decide L1", shown)
        self.assertIn("Parsed tactics  simp L3", shown)
        self.assertIn("\n    simp", shown)
        del row["span"]["tactics"]
        self.assertIn("\n    simp", explanations(profile, name="α", source=source))

    def test_accepted_single_sides_check_map_projected_ranges_and_replacements(self):
        for part, source in (("original", ORIGINAL), ("candidate", CANDIDATE)):
            options = ["--candidate"] if part == "candidate" else []
            for case in ("unsynced", "synced", "wrong_bytes"):
                data = read(REPORT)
                span = next(d["span"] for d in data[part]["profile"]["declarations"] if d["name"] == THEOREM)
                if case == "wrong_bytes":
                    edit = data["edits"][0]
                    edit["replacement"] = "x" * len(edit["replacement"].encode())
                else:
                    if part == "candidate":
                        span["body_end"] = span["tactics"][0]["end"]
                    else:
                        span["body_start"] = span["tactics"][0]["start"]
                    if case == "synced":
                        field = "emitted_source" if part == "candidate" else "source"
                        next(d for d in data["declarations"] if d["name"] == THEOREM)[field] = deepcopy(span)
                with self.subTest(part=part, case=case), patch(
                    "proofspeed_cli.__main__.read", return_value=data
                ), redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                    code = main(["explain", str(REPORT), "--name", THEOREM, "--source", str(source), *options])
                    self.assertEqual(code, 1)
                    self.assertEqual(out.getvalue(), "")
                    self.assertRegex(err.getvalue(), "edit|map")

    def test_each_genuine_single_side_and_unaccepted_trial_is_still_inspectable(self):
        for project in ("Raft", "Counts"):
            root = CHECKED / project
            report = read(root / "proofspeed/report.json")
            candidate = root / (report["module"].replace(".", "/") + ".lean")
            for part, path in (("original", root / "proofspeed/original.txt"), ("candidate", candidate)):
                for declaration in report["declarations"]:
                    name = declaration["name"]
                    self.assertIn(name, explanations(report, part=part, name=name, source=path))
            trial = {"module": report["module"], "accepted": False, "candidate": report["candidate"]}
            self.assertIn("candidate", explanations(trial, part="candidate", source=candidate))
