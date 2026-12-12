"""Reproduce failed control trials without timing or optimizing any new examples."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.cases import CASES, COHORT, ROOT, prepare
from bench.collect import api, digest, fetch
from bench.compare import variant
from bench.evidence import need
from bench.receipts import notice
from proofspeed_cli.compiler import inspect_source
from proofspeed_cli.project import Project
from proofspeed_cli.run import Rejected, read, save, sha


def refactors(case):
    return ROOT / "bench" / ("transfer-refactors.json" if case in COHORT["transfer"] else "refactors.json")


def failed(case):
    for kind in ("model", "tryAtEachStep", "golf"):
        if case in COHORT["transfer"]:
            folder = "transfer-layout" if kind == "golf" else "transfer"
        else:
            folder = "golf" if kind == "golf" else "first-run"
        data = read(ROOT / "results" / folder / f"proofspeed-{case}.json")
        block = data["data"]["blocks"][kind]
        control = block["measurements"]
        need(digest(control) == block["sha256"], "incorrect control receipt")
        if control["status"] == "rejected":
            yield kind, data["source_run"], control


def label(error):
    """Retain a reason code, never a raw diagnostic, path or term."""
    for clue in ("declaration set changed", "removed declaration", "contract mismatch",
                 "changed imports or module visibility", "forbidden axiom", "gains axiom",
                 "unsafe or partial declaration", "unsolved goals", "type mismatch", "unknown identifier",
                 "simp made no progress", "maximum recursion depth", "heartbeat", "admission"):
        if clue in error.detail.lower():
            return clue
    return "unclassified " + error.stage


def trial(p, base, profile, case, kind, root):
    extra = {}
    data = {}
    edit = None
    try:
        edit = variant(p.file.read_bytes(), profile, root / (kind + ".diff"), p, case, kind, root,
                       None, extra)
        data["contract"] = p.compare(base, edit)
        data["stage"] = "passed"
    except Rejected as exc:
        data.update(stage=exc.stage, reason=label(exc))
        if exc.stage == "compile":
            match = re.search(r"\.lean:(\d+):(\d+): error", exc.detail)
            if match:
                data["line"] = int(match[1])
    if kind == "tryAtEachStep":
        data["edits"] = extra["applied"]
        data["suggestions"] = extra["suggestions"]
    source = root / kind / "src" / p.rel.with_suffix(".lean")
    data.update(source_sha256=sha(source), lines=len(source.read_bytes().splitlines()),
                bytes=source.stat().st_size)
    if edit is not None:
        try:
            before = {r["name"]: r for r in profile["declarations"]}
            after = {r["name"]: r for r in p.profile(edit)["declarations"]}
            missing, added = before.keys() - after.keys(), after.keys() - before.keys()
            data.update(removed=len(missing), added=len(added),
                        removed_internal=sum(before[n]["internal"] or before[n]["private"] for n in missing),
                        added_internal=sum(after[n]["internal"] or after[n]["private"] for n in added))
        except Rejected as exc:
            data["profile_failure"] = exc.stage
    return data


def reproduce(work, cohort):
    work.mkdir(parents=True, exist_ok=False)
    for case in COHORT[cohort]:
        path, _ = prepare(case, work / case)
        p = Project(path, CASES[case]["module"], 3600)
        with tempfile.TemporaryDirectory(dir=work) as temp:
            root = Path(temp)
            base = p.compile(p.file.read_bytes(), root / "base")
            profile = inspect_source(p, base)["profile"]
            report = {"case": case, "input_sha256": sha(p.file),
                      "workflow": os.environ["GITHUB_RUN_ID"], "commit": os.environ["GITHUB_SHA"],
                      "refactors_sha256": sha(refactors(case)), "trials": {}}
            for kind, source, old in failed(case):
                row = trial(p, base, profile, case, kind, root)
                row.update(original_run=source, original_stage=old["stage"])
                report["trials"][kind] = row
            validate(report)
            notice("recheck." + case, report)


def validate(report):
    case = report["case"]
    need(report["input_sha256"] == CASES[case]["sha256"]
         and report["refactors_sha256"] == sha(refactors(case)), "different inputs")
    cases = list(failed(case))
    need(set(report["trials"]) == {k for k, _, _ in cases}, "incomplete diagnostic set")
    for kind, run, expected in cases:
        row = report["trials"][kind]
        need(row["original_run"] == run and row["original_stage"] == expected["stage"],
             "wrong source trial")
        if kind == "golf":
            need(row["source_sha256"] == expected["layout"]["candidate"], "layout source drift")


def collect(run, cohort):
    meta = api(f"actions/runs/{run}")
    need(meta["path"] == ".github/workflows/golf.yml" and meta["event"] == "workflow_dispatch"
         and meta["head_branch"] == "main" and meta["conclusion"] == "success", "unexpected workflow")
    [(job, messages)] = list(fetch(run, ROOT / ".work/records"))
    for case in COHORT[cohort]:
        report = messages["recheck." + case]
        need(str(run) == report["workflow"] and report["commit"] == job["ref"] == meta["head_sha"]
             and report["case"] == case, "wrong diagnostic identity")
        validate(report)
        folder = "transfer-diagnostics" if cohort == "transfer" else "diagnostics"
        out = ROOT / "results" / folder / f"{case}.json"
        need(not out.exists() or read(out) == report, "conflicting diagnostic")
        save(out, report)
        for key, item in report["trials"].items():
            print(case, key, item["stage"], item.get("reason"), item.get("removed"), item.get("added"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--work", type=Path)
    mode.add_argument("--collect", type=int)
    cli.add_argument("--cohort", choices=["held_out", "transfer"], default="held_out")
    a = cli.parse_args()
    if a.collect:
        collect(a.collect, a.cohort)
    else:
        reproduce(a.work.resolve(), a.cohort)
