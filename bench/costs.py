"""Extract declaration-level diagnostics from the unchanged compiler trials."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.cases import CASES, COHORT, ROOT
from bench.collect import api, digest, fetch
from bench.evidence import need
from bench.receipts import notice
from proofspeed_cli.run import read, save, sha

CASES_TO_READ = COHORT["held_out"] | COHORT["follow_up"]
ELIGIBLE = CASES_TO_READ | COHORT["transfer"]


def location(entry):
    if entry.get("span"):
        return entry["span"]["line"]
    return next(iter(entry.get("owner_lines", [])), None)


def extract(report):
    original = report["original"]
    rows = original["profile"]["declarations"]
    by_name = {d["name"]: d for d in rows}
    measured = [d for d in rows if d.get("diagnostic") and d["kind"] == "theorem"]
    costs = []
    for d in sorted(measured, key=lambda d: -d["diagnostic"]["allocations"])[:5]:
        diag = d["diagnostic"]
        costs.append({"name": d["name"], "line": location(d), "helper": not d.get("span"),
                      "value_nodes": d["value_nodes"], "unfolds": diag["unfolds"],
                      "allocations": diag["allocations"],
                      "most_unfolded": [[item["constant"], item["count"]] for item in diag["reductions"][:3]]})
    edits = report.get("proposals", [])
    attempts = [{"name": row["name"], "line": location(by_name[row["name"]]), "rule": row["rule"],
                 "start": row["start"], "end": row["end"]} for row in edits]
    return {"module": report["module"], "source_sha256": original["source"]["sha256"],
            "declarations": len(rows), "diagnosed": len(measured), "most_allocations": costs,
            "unfolds": sum(d["diagnostic"]["unfolds"] for d in measured), "sites": attempts,
            "affected": len(report.get("affected", [])), "accepted": report["accepted"]}


def validate(doc, source):
    case = doc["case"]
    need(case in ELIGIBLE and doc["source_run"] == str(source["source_run"]), "different case or run")
    d = source["data"]["decision"]
    spec = CASES[case]
    src = doc["profile"]
    need(d["case"] == case and doc["decision_sha256"] == d["measurement_sha256"] and
         src["source_sha256"] == d["original"]["source"]["sha256"] == spec["sha256"] and
         src["module"] == spec["module"] and src["accepted"] == d["accepted"] and
         src["declarations"] == d["original"]["declarations"] and
         src["diagnosed"] == d["original"]["theorems"] and src["unfolds"] == d["original"]["unfolds"] and
         src["affected"] == d["affected_count"] and len(src["sites"]) == d["proposals"],
         "profile and published decision disagree")
    sites = src["most_allocations"]
    need(len(sites) == min(5, src["diagnosed"]) and len({r["name"] for r in sites}) == len(sites)
         and sorted(sites, key=lambda r: -r["allocations"]) == sites, "invalid diagnostic rank")
    for row in sites:
        need(row["value_nodes"] > 0 and row["allocations"] >= 0 and
             sum(n for _, n in row["most_unfolded"]) <= row["unfolds"] <= src["unfolds"], "invalid counts")
    for site in src["sites"]:
        need(0 <= site["start"] < site["end"] <= d["original"]["source"]["bytes"], "invalid proposal range")


def source_case(case):
    folder = ("transfer" if case in COHORT["transfer"] else
              "large" if case in COHORT["follow_up"] else "first-run")
    return read(ROOT / "results" / folder / ("proofspeed-" + case + ".json"))


def emit(folder, run, dataset):
    case = dataset.removeprefix("proofspeed-")
    if case not in ELIGIBLE:
        return
    [report] = list(folder.rglob("report.json"))
    decision = folder / "decision.json"
    doc = {"case": case, "source_run": run, "decision_sha256": sha(decision),
           "report_sha256": sha(report), "profile": extract(read(report))}
    # Match the exact input report to the decision in the same artifact. This
    # also permits collecting a new batch in a single run. Collection must
    # independently match the compact receipt saved under results/.
    decision_data = read(decision)
    decision_data["measurement_sha256"] = doc["decision_sha256"]
    decision_data["affected_count"] = len(decision_data["affected"])
    validate(doc, {"source_run": run, "data": {"decision": decision_data}})
    values = doc["profile"]["most_allocations"]
    notice("cost-header", {"digest": digest(doc), "profile": {k: v for k, v in doc["profile"].items()
                                                               if k != "most_allocations"},
                           **{k: v for k, v in doc.items() if k != "profile"}})
    for j, row in enumerate(values):
        notice("cost." + str(j), row)


def collect(run):
    meta = api("actions/runs/" + str(run))
    need(meta["path"] == ".github/workflows/receipts.yml" and meta["event"] == "workflow_dispatch" and
         meta["head_branch"] == "main" and meta["conclusion"] == "success", "unexpected cost reader")
    for job, notes in fetch(run, ROOT / ".work/records"):
        if "cost-header" not in notes:
            continue
        doc = notes["cost-header"]
        check = doc.pop("digest")
        doc["profile"]["most_allocations"] = [notes[f"cost.{i}"] for i in range(min(5, doc["profile"]["diagnosed"]))]
        need(job["ref"] == meta["head_sha"] and job["name"] == "proofspeed-" + doc["case"] and
             check == digest(doc), "corrupt source diagnostic")
        validate(doc, source_case(doc["case"]))
        output = ROOT / "results/source-costs" / (doc["case"] + ".json")
        data = {**doc, "reader_run": str(run), "reader_commit": job["ref"]}
        need(not output.exists() or read(output) == data, "another profile is already recorded")
        save(output, data)
        print(doc["case"], doc["profile"]["diagnosed"], "instrumented theorems")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    action = cli.add_mutually_exclusive_group(required=True)
    action.add_argument("--collect", type=int)
    action.add_argument("--input", type=Path)
    cli.add_argument("--run")
    cli.add_argument("--dataset")
    args = cli.parse_args()
    if args.collect:
        collect(args.collect)
    else:
        if not args.dataset or not args.run:
            cli.error("supply a public run number and artifact name")
        try:
            emit(args.input, args.run, args.dataset)
        except Exception as exc:
            print("::error title=Profile verification::" +
                  str(exc)[-500:].replace("%", "%25").replace("\n", "%0A").replace("\r", "%0D"))
            raise
