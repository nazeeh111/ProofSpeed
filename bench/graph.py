"""Measure and verify local GRH replay separately from the Main wrapper.

The raw per-module readings are published in original replay order. The
transport uses inventory positions to stay within the Checks message limit.
The reconstructed document must hash to the runner's graph.json before use.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.cases import ROOT
from bench.collect import api, digest, fetch
from bench.evidence import need
from bench.geometry.rebuild import recipe
from bench.receipts import notice
from bench.whole import PIN, STATEMENTS, TARGET, plan
from proofspeed_cli.check import FOUNDATIONS
from proofspeed_cli.inspect import replay_tree
from bench.checkpoint import RestoredProject
from proofspeed_cli.run import read, save, sha

BASE = ROOT / "results/downstream"
FIELDS = ["count", "replayed", "replay_commands", "kernel_ns", "kernel_allocations"]


def tracked(edition):
    cases = [edition + "-pullbacks"]
    if edition == "grh-compact":
        cases.append(edition + "-geometry")
    return sorted({name for case in cases
                   for name in recipe(case)[1]["data"]["decision"]["contract"]["changed"]})


def expected(edition, case):
    files, _, _ = plan(edition)
    result = {name: row["sha256"] for name, row in files.items()}
    if case not in ("base", "original"):
        _, doc, _, _ = recipe(case)
        screen = doc["data"]["screen"]
        need(edition == screen["edition"] and screen["module"] == TARGET[edition],
             "wrong project or target")
        result[TARGET[edition]] = doc["data"]["decision"]["output_sha256"]
    return result


def verify_build(state):
    ed, case = state["edition"], state["recipe"]
    files, base, rest = plan(ed)
    n = len(base) if case == "base" else len(files)
    need(state["upstream"] == PIN["rev"] and state["target"] == TARGET[ed] and
         state["total"] == len(files) and state["base"] == len(base) and
         state["downstream_including_target"] == len(rest), "unexpected graph")
    need(0 < state["built"] <= n and state["complete"] == (state["built"] == n),
         "incorrect build coverage")
    need(state["contract"]["theorems"] == STATEMENTS and
         state["contract"]["statements_sha256"] == files["Statements"]["sha256"] and
         state["contract"]["main_sha256"] == files["Main"]["sha256"], "root statement drift")
    if case in ("base", "original"):
        need(state["transformation"] is None, "changed reference")
    else:
        path, doc, _, _ = recipe(case)
        need(state["transformation"] == {
            "module": TARGET[ed], "source_sha256": expected(ed, case)[TARGET[ed]],
            "receipt_sha256": sha(path)}, "unmeasured replacement")
    if state["complete"] and case != "base":
        main = state["main"]
        need(set(main["axioms"]) == set(STATEMENTS) and
             all(set(xs) <= set(FOUNDATIONS) for xs in main["axioms"].values()), "incorrect root scope")
        for label in ["consumer", "lean", "lean4lean"]:
            cost = main[label]
            need(cost["exit_code"] == 0 and cost["wall_ns"] > 0 and cost["peak_rss_bytes"] > 0,
                 "failed root check")
        need(main["lean"]["replay_commands"] == main["lean4lean"]["declarations"] >= len(STATEMENTS),
             "incomplete wrapper replay")
    else:
        need("main" not in state and state["objects_bytes"] > 0 and
             re.fullmatch("[0-9a-f]{64}", state["objects_sha256"]), "missing checkpoint")


def verify_graph(record):
    ed, case = record["edition"], record["recipe"]
    need(case != "base" and record["upstream"] == PIN["rev"], "unexpected graph source")
    graph = record["tree"]
    need(graph["root"] == "Main" and graph["modules"][-1]["module"] == "Main"
         and set(graph["axioms"]) <= set(FOUNDATIONS), "incorrect replay scope")
    need(sorted(graph["used_by"]) == tracked(ed)
         and all(set(roots) <= set(STATEMENTS) for roots in graph["used_by"].values()),
         "incorrect public root trace")
    sources = expected(ed, case)
    need(len(graph["modules"]) == len(sources), "incomplete replay")
    files, _, _ = plan(ed)
    seen = set()
    for row in graph["modules"]:
        name = row["module"]
        need(name not in seen and name in sources and row["source_sha256"] == sources[name],
             "incorrect replayed source")
        need(set(files[name]["imports"]) & files.keys() <= seen, "local dependency missing at replay")
        need(all(type(row[k]) is int and row[k] >= 0 for k in FIELDS)
             and row["count"] >= row["replayed"] >= row["replay_commands"], "invalid module reading")
        seen.add(name)
    need(graph["closure_count"] >= graph["replayed"] and record["process"]["exit_code"] == 0
         and record["process"]["peak_rss_bytes"] > 0 and
         0 < graph["kernel_ns"] <= record["process"]["wall_ns"], "inconsistent replay")
    for key in ("count", "replayed", "kernel_ns", "kernel_allocations"):
        need(graph[key] == sum(r[key] for r in graph["modules"]), "wrong " + key)


def measure_graph(project, out, state, state_sha):
    verify_build(state)
    target = RestoredProject(project, "Main", 18000, expected(project.name, state["recipe"]))
    data = replay_tree(target, tracked(state["edition"]))
    data.update(edition=state["edition"], upstream=state["upstream"], recipe=state["recipe"],
                build_run=state["source_run"], build_state_sha256=state_sha,
                source_run=os.environ.get("GITHUB_RUN_ID"), commit=os.environ.get("GITHUB_SHA"))
    target.check_stable()
    data["objects"] = target.objects
    verify_graph(data)
    save(out / "graph.json", data)
    print("Replayed", len(data["tree"]["modules"]), "modules", flush=True)


def pages(data):
    if "effects" in data:
        from bench.effects import pages as diagnostic_pages
        return diagnostic_pages(data)
    verify_graph(data)
    codes = {n: i for i, n in enumerate(sorted(expected(data["edition"], data["recipe"])))}
    doc = deepcopy(data)
    rows = [[codes[row["module"]], *[row[f] for f in FIELDS]]
            for row in doc["tree"].pop("modules")]
    result = {"graph": {"measurement_sha256": digest(data), "record": doc}}
    for index in range(0, len(rows), 55):
        result[f"rows.{index // 55}"] = rows[index:index+55]
    return result


def restore(packets):
    head = packets["graph"]
    doc = deepcopy(head["record"])
    files = sorted(expected(doc["edition"], doc["recipe"]).items())
    rows = []
    for n in range((len(files) + 54) // 55):
        for code, *values in packets[f"rows.{n}"]:
            need(type(code) is int and 0 <= code < len(files), "wrong module position")
            module, source = files[code]
            rows.append({"module": module, "source_sha256": source,
                         **dict(zip(FIELDS, values, strict=True))})
    doc["tree"]["modules"] = rows
    need(digest(doc) == head["measurement_sha256"], "graph differs from original measurements")
    verify_graph(doc)
    return doc


def reference(folder, run):
    path = folder / f"{run}.json"
    value = read(path)
    need(value["source_run"] == str(run), "incorrect build identity")
    verify_build(value)
    return value


def check_link(data, folder):
    if any(k in data for k in ("pairs", "effects", "library", "export_pairs", "checker_pairs", "checker_partial")):
        if "checker_pairs" in data or "checker_partial" in data:
            from bench.checker_pairs import validate
        elif "export_pairs" in data:
            from bench.export_pairs import validate
        elif "library" in data:
            from bench.bundles import validate
        elif "effects" in data:
            from bench.effects import validate
        else:
            from bench.paired import validate
        def referenced(run, key):
            obj = read(folder / f"{run}.json")
            need(obj["source_run"] == run and key in obj, "unrelated protocol receipt")
            return obj
        need(data["local_rebuild"] is False, "local run in published comparison")
        settings = data["protocol"]
        sides = [{"build": reference(folder, settings[label]["run"]),
                  "graph": referenced(settings[label]["graph_run"], "tree")}
                 for label in ["original", "rewrite"]]
        sides[1]["interfaces"] = referenced(settings["interface_run"], "interfaces")
        if "export_pairs" in data:
            for label, part in zip(("original", "rewrite"), sides, strict=True):
                ids = {r["nanoda_run"] for r in data["export_pairs"] if r["side"] == label}
                need(len(ids) == 1, "ambiguous five-root reference")
                ref = referenced(ids.pop(), "kernel")
                need(ref["kernel"] == "nanoda" and ref["build_run"] == part["build"]["source_run"],
                     "independent reference for a different build")
                part["nanoda"] = ref
        validate(data, *sides)
        return
    if "interfaces" in data:
        from bench.interfaces import validate
        validate(data, reference(folder, data["reference_run"]), reference(folder, data["build_run"]))
        return
    if "kernel" in data:
        from bench.kernels import validate
        validate(data, reference(folder, data["build_run"]), folder)
        return
    if "tree" in data:
        verify_graph(data)
        build = reference(folder, data["build_run"])
        need(build["state_sha256"] == data["build_state_sha256"] and
             build["complete"] and (data["edition"], data["recipe"]) == (build["edition"], build["recipe"]),
             "wrong source checkpoint")
        return
    verify_build(data)
    if "previous_run" in data:
        old = reference(folder, data["previous_run"])
        need(data["edition"] == old["edition"] and old["recipe"] in ("base", data["recipe"])
             and data["resumed"] == old["built"] <= data["built"], "wrong previous checkpoint")


def collect(run, folder):
    meta = api(f"actions/runs/{run}")
    need(meta["conclusion"] == "success" and meta["path"] == ".github/workflows/downstream.yml" and
         meta["head_branch"] == "main" and meta["event"] == "workflow_dispatch", "unexpected run")
    jobs = list(fetch(run, ROOT / ".work/records"))
    need(len(jobs) in (1, 2, 4, 7), "unexpected job count")
    job, messages = jobs[0]
    if len(jobs) == 7 or (len(jobs) == 4 and "checker-pairs" in messages):
        from bench.checker_pairs import join, restore as restore_checks
        need(all(item["ref"] == meta["head_sha"] for item, _ in jobs), "wrong paired job identity")
        pieces = [restore_checks(rows) for _, rows in jobs]
        mode = "checker-split" if len(jobs) == 7 else "checker-pairs"
        need(all(item["name"] == f"{p['edition']} / {p['recipe']} / {mode} / part-{p['worker']['part']}"
                 for p, (item, _) in zip(pieces, jobs)), "different checker pair assignment")
        data = join(pieces)
    elif len(jobs) in (2, 4):
        from bench.module_checks import join, restore as restore_modules
        need(all(item["ref"] == meta["head_sha"] for item, _ in jobs), "wrong kernel job identity")
        pieces = [restore_modules(data) for _, data in jobs]
        need(all(f"part-{part['part']}" in item["name"] for part, (item, _) in zip(pieces, jobs)),
             "different module assignment")
        data = join(pieces)
    elif "five-root" in messages:
        from bench.export_pairs import restore as restore_exports
        data = restore_exports(messages)
    elif "library" in messages:
        data = messages["library"]["record"]
        need(messages["library"]["digest"] == digest(data), "complete library digest mismatch")
    elif "effects" in messages:
        from bench.effects import restore as restore_diagnostics
        data = restore_diagnostics(messages)
    elif "paired" in messages:
        from bench.paired import restore as restore_pairs
        data = restore_pairs(messages)
    elif "interfaces" in messages:
        from bench.interfaces import restore as restore_interfaces
        data = restore_interfaces(messages)
    elif "independent" in messages:
        data = messages["independent"]["record"]
        need(messages["independent"]["digest"] == digest(data), "independent result digest mismatch")
    else:
        data = restore(messages) if "graph" in messages else messages["downstream"]
    need(data["source_run"] == str(run) and data["commit"] == job["ref"] == meta["head_sha"],
         "wrong source identity")
    check_link(data, folder)
    path = folder / f"{run}.json"
    need(not path.exists() or read(path) == data, "another receipt is already recorded")
    save(path, data)
    part = next((k for k in ("pairs", "effects", "library", "export_pairs", "checker_pairs", "checker_partial", "interfaces") if k in data), data.get("kernel", "replay"))
    print(run, data["edition"], data["recipe"], data.get("built", part),
          data.get("complete", "checker_partial" not in data))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cmds = cli.add_subparsers(dest="operation", required=True)
    writer = cmds.add_parser("emit")
    writer.add_argument("path", type=Path)
    writer.add_argument("half", type=int, choices=[0, 1])
    reader = cmds.add_parser("collect")
    reader.add_argument("runs", nargs="+", type=int)
    commands = cli.parse_args()
    if commands.operation == "emit":
        for number, (key, packet) in enumerate(pages(read(commands.path)).items()):
            if number % 2 == commands.half:
                notice(key, packet)
    else:
        for run in commands.runs:
            collect(run, BASE)
