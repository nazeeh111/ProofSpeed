"""Retrieve diagnostic checker stops without treating them as performance measurements."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.cases import ROOT
from bench.collect import api, fetch
from bench.evidence import need
from bench.graph import BASE, check_link
from bench.module_checks import assignment
from proofspeed_cli.run import read, save


def validate(rows):
    scan = rows["checker-scan"]
    need(scan["scope"] == "diagnostic" and scan["kernel"] == "lean4lean"
         and re.fullmatch("[0-9a-f]{64}", scan["binary_sha256"])
         and re.fullmatch("[0-9a-f]{40}", scan["commit"])
         and re.fullmatch("[1-9][0-9]*", scan["source_run"]), "invalid checker scan")
    need(re.fullmatch("[1-9][0-9]*", scan["graph_run"]), "invalid graph run")
    baseline = read(BASE / (scan["graph_run"] + ".json"))
    need(baseline["source_run"] == scan["graph_run"] and "tree" in baseline, "invalid diagnostic graph")
    check_link(baseline, BASE)
    need(all(scan[k] == baseline[k] for k in
             ("edition", "recipe", "upstream", "build_run", "build_state_sha256")),
         "different diagnostic checkpoint")
    blobs = scan["objects"]
    need(blobs["modules"] == len(baseline["tree"]["modules"]) and blobs["bytes"] > 0
         and blobs["parts"] >= blobs["modules"] and re.fullmatch("[0-9a-f]{64}", blobs["parts_sha256"]),
         "invalid checked objects")
    if "objects" in baseline:
        need(baseline["objects"] == blobs, "different diagnostic objects")
    names = assignment(scan["edition"], scan["part"], 4)
    focus = scan.get("focus")
    if focus:
        need(focus in names and "focused-check" in rows, "module outside diagnostic group")
        names = [focus]
        item = rows["focused-check"]
        need(item["module"] == focus and
             ((item["stop"] and rows.get("stop.0") == item) or
              (item["stop"] is None and item["exit"] == scan["failed"] == 0 and
               item["logged_additions"] == next(r["replay_commands"] for r in baseline["tree"]["modules"]
                                                if r["module"] == focus))), "inconsistent focused outcome")
    stops = {k: r for k, r in rows.items() if k.startswith("stop.")}
    need(scan["invocations"] == len(names) and len(stops) == scan["failed"], "incomplete diagnostic run")
    for label, item in stops.items():
        i = int(label.split(".")[1])
        need(0 <= i < len(names) and label == f"stop.{i}" and item["module"] == names[i]
             and item["seconds"] > 0 and item["stop"] in ("RSS limit", "timeout", "coverage mismatch", "nonzero exit"),
             "wrong diagnostic stop")
        if item["stop"] == "RSS limit":
            need(item["sampled_rss_bytes"] > scan["max_rss_bytes"] > 0, "RSS limit not reached")
        if item["stop"] == "timeout":
            need(item["seconds"] >= scan["timeout_seconds"] > 0, "timeout not reached")
        if item["stop"] == "nonzero exit":
            need(item["exit"] != 0, "nonzero exit not observed")


def collect(run):
    meta = api(f"actions/runs/{run}")
    need(meta["path"] == ".github/workflows/downstream.yml" and meta["head_branch"] == "main"
         and meta["event"] == "workflow_dispatch" and meta["conclusion"] == "success", "unexpected diagnostic workflow")
    [(job, rows)] = list(fetch(run, ROOT / ".work/records"))
    scan = rows["checker-scan"]
    need(job["name"] == f"{scan['edition']} / {scan['recipe']} / lean4lean-scan / part-0" and
         job["ref"] == meta["head_sha"] == scan["commit"] and scan["source_run"] == str(run),
         "wrong diagnostic job")
    validate(rows)
    path = ROOT / "results/checker-scans" / (str(run) + ".json")
    need(not path.exists() or read(path) == rows, "conflicting diagnostic record")
    save(path, rows)
    print(run, "diagnostic only", scan["invocations"], "invocations,", scan["failed"], "stops")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=int)
    for run in parser.parse_args().runs:
        collect(run)
