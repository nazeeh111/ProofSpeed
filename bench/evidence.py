"""Require a complete, positively accepted timing decision for each distributed trial."""
from __future__ import annotations

import re

from bench.cases import CASES, ROOT
from bench.collect import digest as serialized_digest
from proofspeed_cli.check import check_changed_export, median_regression, regression
from proofspeed_cli.optimize import Edit, apply
from proofspeed_cli.run import Rejected, digest, read, sha

CHECKERS = ("leanchecker", "lean4lean", "nanoda")
REQUIRED = ("lean", "export", *CHECKERS)


def need(condition, detail):
    if not condition:
        raise Rejected("evidence", detail)


def positive(row, key):
    return type(row.get(key)) is int and row[key] > 0


def accepted(data, expected_pairs, *, clean_printer=False, historical=False):
    """Recompute the recorded decision. Byte equality alone does not establish a gain."""
    try:
        return _accepted(data, expected_pairs, clean_printer, historical)
    except (KeyError, IndexError, TypeError, ValueError, AttributeError) as exc:
        raise Rejected("evidence", "incomplete release receipt") from exc


def _accepted(data, expected_pairs, clean_printer, historical):
    d = data["decision"]
    need(d["accepted"] is True and d["reasons"] == [] and not d.get("failure"), "unaccepted trial")
    need(d["output_sha256"] == d["candidate"]["source"]["sha256"], "unmeasured output")
    need(d["output_sha256"] != d["original"]["source"]["sha256"], "unchanged source")
    need(d["candidate"]["declarations"] == d["original"]["declarations"], "declaration coverage mismatch")
    samples = {}
    for side in ("original", "candidate"):
        block = data["blocks"][side]
        rows = block["measurements"]
        need(serialized_digest(rows) == block["sha256"], "measurement digest mismatch")
        need(len(rows) == expected_pairs and expected_pairs >= 3, "wrong number of pairs")
        first = rows[0]
        samples[side] = rows
        for i, row in enumerate(rows):
            position = 1 if (i % 2 == 0) == (side == "original") else 2
            need(row["round"] == i + 1 and row["position"] == position, "missing or misordered round")
            for phase in REQUIRED:
                x = row[phase]
                need(x["exit_code"] == 0 and positive(x, "wall_ns") and positive(x, "peak_rss_bytes"),
                     f"missing timing or unsuccessful {phase}")
            for name in CHECKERS:
                need(row[name]["accepted"] is True, f"unverified {name}")
            lean, module, independent = row["lean"], row["lean4lean"], row["nanoda"]
            need(positive(lean, "kernel_ns") and positive(lean, "kernel_allocations"), "missing kernel metrics")
            need(lean["count"] == d[side]["declarations"], "wrong module size")
            need(positive(module, "declarations") and
                 module["declarations"] == first["lean4lean"]["declarations"] ==
                 lean.get("replay_commands", module["declarations"]), "inconsistent module checker")
            need(positive(independent, "declarations") and
                 independent["declarations"] == first["export"]["declaration_count"],
                 "inconsistent closure coverage")
            if clean_printer:
                need(independent["pretty_printer_errors"] == 0 and
                     independent["axioms"] == first["export"]["axioms"], "incomplete axiom receipt")
            need(re.fullmatch("[a-f0-9]{64}", row["export"]["sha256"]) and
                 row["export"]["sha256"] == first["export"]["sha256"], "changed closure digest")
    check_changed_export(samples)
    gate = median_regression if historical else regression
    need(not gate(samples["original"], samples["candidate"]), "recorded performance failed")
    return samples


def development(case, doc, *, clean_printer=False):
    info = doc["data"]
    env, d = info["environment"], info["decision"]
    need(env["case"] == d["case"] == case and env["input"] == CASES[case] and
         str(doc["source_run"]) == env["workflow_run"], "case or run mismatch")
    need(info.get("package_check") and all(info["package_check"][k]["exit_code"] == 0
                                          for k in ["build", "import"]), "package check missing")
    need(d["changed"] and len(d["changed"]) == d["changed_count"], "incomplete changed names")
    return accepted(info, 5, clean_printer=clean_printer)


def distribution(case, library):
    """Bind both accepted runs and their exact edited bytes to the released module."""
    report = read(library / "proofspeed/report.json")
    evidence = report["performance_evidence"]
    state = read(library / "proofspeed/state.json")
    old = (library / "proofspeed/original.txt").read_bytes()
    new = (library / state["file"]).read_bytes()
    need(report["accepted"] is True and report["reasons"] == [] and evidence["case"] == case,
         "unapproved release package")
    need(digest(old) == state["original"] and digest(new) == state["emitted"], "state mismatch")
    for folder in ["recheck", "validation"]:
        path = ROOT / "results" / folder / f"proofspeed-{case}.json"
        doc = read(path)
        samples = development(case, doc, clean_printer=folder == "validation")
        if folder == "recheck":
            need(evidence["sha256"] == sha(path) and evidence["run"] == doc["source_run"] and
                 evidence["ref"] == doc["data"]["environment"]["commit"], "unbound evidence")
        d = doc["data"]["decision"]
        edited = apply(old, [Edit(**e) for e in doc["data"]["edits"]])
        need(digest(old) == d["original"]["source"]["sha256"] and
             digest(edited) == d["output_sha256"] == evidence["measured_source"] and
             new.startswith(edited) and len(new) == len(edited) + evidence["release_notice_bytes"],
             "distribution is not the measured proof")
        need(sorted(report["contract"]["changed"]) == sorted(d["changed"]), "changed names differ")
        for variant, rows in samples.items():
            live = report["verification"][variant][0]
            need(live["export"]["sha256"] == rows[0]["export"]["sha256"] and
                 live["lean4lean"]["declarations"] == rows[0]["lean4lean"]["declarations"] and
                 live["nanoda"]["declarations"] == rows[0]["nanoda"]["declarations"],
                 "replayed closure or scope differs from the measured one")
    return report
