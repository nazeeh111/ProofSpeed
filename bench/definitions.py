"""Use the read-only definition profiler on the two original GRH checkpoints."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.cases import ROOT
from bench.checkpoint import RestoredProject
from bench.collect import api, digest, fetch
from bench.evidence import need
from bench.graph import BASE, expected, reference
from bench.receipts import notice
from proofspeed_cli.compiler import profile
from proofspeed_cli.run import read, save, sha

TARGETS = {
    "grh": ("Lib.PadicComparison.Primitive.PeriodCoefficients", "New.Variety.tiltTheory"),
    "grh-compact": ("Lib.PadicComparison.Primitive.TiltedTheory", "tiltTheory"),
}


def validate(record, build):
    ed = build["edition"]
    module, name = TARGETS[ed]
    need(build["complete"] and build["recipe"] == "original" and record["edition"] == ed
         and record["build_run"] == build["source_run"] and record["build_state_sha256"] == build["state_sha256"]
         and record["upstream"] == build["upstream"] and record["source_sha256"] == expected(ed, "original")[module]
         and record["module"] == module and record["lean"] == "4.35.0", "wrong definition profile")
    need(record["objects"]["modules"] == build["total"] and record["objects"]["bytes"] > 0
         and re.fullmatch("[0-9a-f]{64}", record["objects"]["parts_sha256"]), "missing object fingerprints")
    definition = record["definition"]
    need(definition["name"] == name and definition["definition_location"]["name"] == name
         and definition["definition_location"]["line"] > 0 and definition["kind"] == "definition"
         and definition["value_nodes"] > 0 and definition["span"] is None
         and record["diagnosed_definitions"] > 0 and record["checked"] >= record["diagnosed_definitions"],
         "invalid definition scope")
    diag = definition["diagnostic"]
    reds = diag["reductions"]
    need(diag["ns"] > 0 and diag["allocations"] > 0 and
         all(row["constant"] and row["count"] > 0 for row in reds) and
         sum(row["count"] for row in reds) <= diag["unfolds"] and
         len(reds) <= 12 and sorted(reds, key=lambda r: -r["count"]) == reds, "invalid reduction counters")
    need(record["module_kernel_ns"] > 0 and record["module_kernel_allocations"] > 0
         and record["unchanged"] is True, "missing reference recheck")


def run(project, out, state, state_sha):
    ed = state["edition"]
    module, name = TARGETS[ed]
    need(state["recipe"] == "original", "definition trials use the original graph")
    p = RestoredProject(project, module, 5400, expected(ed, "original"))
    p.require_resolution(module, p.cached_olean, p.env, out)
    data, hit = profile(p, out / "work", definitions=True, fresh=True)
    p.check_stable()
    pr = data["profile"]
    need(not hit and not data["baseline"]["changed"] and pr["count"] == data["baseline"]["checked"],
         "recompiled source differed from checkpoint")
    defs = [r for r in pr["declarations"] if r["kind"] == "definition" and r["diagnostic"]]
    [entry] = [r for r in defs if r["name"] == name]
    keys = ("name", "kind", "value_nodes", "axioms", "definition_location", "span", "diagnostic")
    record = {"source_run": os.getenv("GITHUB_RUN_ID"), "commit": os.getenv("GITHUB_SHA"),
              "edition": ed, "module": module, "build_run": state["source_run"], "build_state_sha256": state_sha,
              "upstream": state["upstream"], "lean": p.version, "objects": p.objects,
              "probe_sha256": sha(p.probe), "source_sha256": data["source"]["sha256"], "unchanged": True,
              "module_kernel_ns": pr["kernel_ns"], "module_kernel_allocations": pr["kernel_allocations"],
              "definition": {k: entry[k] for k in keys}, "checked": pr["count"], "diagnosed_definitions": len(defs)}
    validate(record, {**state, "state_sha256": state_sha})
    save(out / "definition.json", record)
    notice("definition", {"record": record, "digest": digest(record)})


def collect(run_id):
    meta = api(f"actions/runs/{run_id}")
    need(meta["path"] == ".github/workflows/downstream.yml" and meta["head_branch"] == "main"
         and meta["event"] == "workflow_dispatch" and meta["conclusion"] == "success", "unexpected workflow")
    [(job, messages)] = list(fetch(run_id, ROOT / ".work/records"))
    receipt = messages["definition"]
    record = receipt["record"]
    need(digest(record) == receipt["digest"] and str(run_id) == record["source_run"]
         and meta["head_sha"] == job["ref"] == record["commit"]
         and job["name"] == f"{record['edition']} / original / definitions / part-0", "wrong definition job")
    validate(record, reference(BASE, record["build_run"]))
    target = ROOT / "results/definitions" / (record["edition"] + ".json")
    need(not target.exists() or read(target) == record, "another measurement already recorded")
    save(target, record)
    print(record["edition"], record["definition"]["name"], record["definition"]["diagnostic"]["unfolds"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("runs", nargs="+", type=int)
    for source in cli.parse_args().runs:
        collect(source)
