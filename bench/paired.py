"""Alternate complete GRH graphs on one host after checking the two builds.

These are follow-up observations, separate from the module selection trials.
The focus set comes from compiled proof differences, never from timings.
"""
from __future__ import annotations

from contextlib import ExitStack
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import tempfile

from bench.collect import digest
from bench.evidence import need
from bench.graph import expected, tracked, verify_build, verify_graph
from bench.receipts import notice
from bench.whole import PIN, TARGET, local_copy, plan
from proofspeed_cli.inspect import replay_tree
from bench.checkpoint import RestoredProject
from proofspeed_cli.run import read, save, sha

ORDER = ("original", "rewrite", "rewrite", "original") * 2
TIMES = ("read_ns", "import_ns", "kernel_ns", "audit_ns")


def scope(tree):
    """Bind all source hashes, check counts, root traces and replay order."""
    data = {k: v for k, v in tree.items() if k not in (*TIMES, "modules", "kernel_allocations")}
    data["modules"] = [{k: v for k, v in row.items() if k not in ("kernel_ns", "kernel_allocations")}
                       for row in tree["modules"]]
    return digest(data)


def allocations(tree):
    return digest([[r["module"], r["kernel_allocations"]] for r in tree["modules"]])


def protocol(before, after):
    interface = after["interfaces"]
    need(interface["build_run"] == after["build"]["source_run"] and
         interface["reference_run"] == before["build"]["source_run"], "different build pair")
    ed = after["build"]["edition"]
    focus = sorted(interface["interfaces"]["changes"])
    need(TARGET[ed] in focus, "missing transformed module")
    data = {"edition": ed, "recipe": after["build"]["recipe"], "upstream": PIN["rev"],
            "focus": focus, "interface_run": interface["source_run"]}
    for side, case in (("original", before), ("rewrite", after)):
        graph = case["graph"]
        build = case["build"]
        need(graph["build_run"] == build["source_run"] and graph["edition"] == ed,
             "wrong graph for paired replay")
        data[side] = {"run": build["source_run"], "state_sha256": build["state_sha256"],
                      "graph_run": graph["source_run"], "scope_sha256": scope(graph["tree"])}
    return data


def summarize(row, side, settings):
    verify_graph(row)
    tree = row["tree"]
    fingerprint = scope(tree)
    need(fingerprint == settings[side]["scope_sha256"], "unexpected graph or root trace")
    modules = {r["module"]: r for r in tree["modules"]}
    return {"side": side, "process": row["process"], "scope_sha256": fingerprint,
            "allocations_sha256": allocations(tree), "kernel_allocations": tree["kernel_allocations"],
            "focus": {n: {k: modules[n][k] for k in ("kernel_ns", "kernel_allocations")}
                      for n in settings["focus"]}, **{k: tree[k] for k in TIMES}}


def validate(record, before, after):
    settings = protocol(before, after)
    need(record["protocol"] == settings and record["recipe"] == settings["recipe"] and
         record["edition"] == settings["edition"] and record["build_run"] == settings["rewrite"]["run"],
         "unrelated paired project data")
    need(record["lean"] == "4.35.0" and record["cache"]["threads"] == 1 and
         record["cache"]["process"] == "fresh" and record["cache"]["page_cache"] == "uncontrolled"
         and re.fullmatch("[0-9a-f]{64}", record["probe_sha256"]), "missing replay configuration")
    rows = record["pairs"]
    need(tuple(row["side"] for row in rows) == ORDER, "incomplete or unbalanced pairs")
    for row in rows:
        ref = before if row["side"] == "original" else after
        process = row["process"]
        need(row["scope_sha256"] == settings[row["side"]]["scope_sha256"] and
             sorted(row["focus"]) == settings["focus"], "inconsistent source or declaration scope")
        need(process["exit_code"] == 0 and process["peak_rss_bytes"] > 0 and
             all(type(row[k]) is int and row[k] > 0 for k in (*TIMES, "kernel_allocations")) and
             sum(row[k] for k in TIMES) <= process["wall_ns"], "invalid replay process")
        for key in ("kernel_ns", "kernel_allocations"):
            values = [r[key] for r in row["focus"].values()]
            need(all(type(v) is int and v >= 0 for v in values) and 0 < sum(values) <= row[key],
                 "incorrect changed-module subtotal")
        need(re.fullmatch("[0-9a-f]{64}", row["allocations_sha256"]), "missing allocation digest")
        tree = ref["graph"]["tree"]
        if row["allocations_sha256"] == allocations(tree):
            need(row["kernel_allocations"] == tree["kernel_allocations"] and all(
                m["kernel_allocations"] == row["focus"][m["module"]]["kernel_allocations"]
                for m in tree["modules"] if m["module"] in row["focus"]), "different allocation totals")


def process_guard(orig, trial, label, pct, floor):
    issues = []
    a, b = median(orig), median(trial)
    if b > a + max(floor, pct*a/100):
        issues.append(f"{label} regressed")
    if all(y - x > max(floor, x/100) for x, y in zip(orig, trial, strict=True)):
        issues.append(f"{label} regressed in every pair")
    return issues


def slowdowns(record):
    """An extra veto for shipping a full graph. Module selection is separate."""
    if tuple(row["side"] for row in record["pairs"]) != ORDER:
        return ["incomplete or unbalanced full-project comparison"]
    orig, trial = ([r for r in record["pairs"] if r["side"] == side] for side in ("original", "rewrite"))
    if any(row["process"]["exit_code"] != 0 for row in record["pairs"]):
        return ["failed full-project check"]
    issues = []
    for key, label, pct, floor in [("kernel_ns", "kernel time", 10, 5_000_000),
                                   ("wall_ns", "process time", 10, 5_000_000),
                                   ("peak_rss_bytes", "peak RSS", 5, 1 << 20)]:
        def cost(row):
            return row[key] if key == "kernel_ns" else row["process"][key]
        issues += process_guard([cost(x) for x in orig], [cost(x) for x in trial],
                                f"whole-project {label}", pct, floor)
    if median(x["kernel_allocations"] for x in trial) >= median(x["kernel_allocations"] for x in orig):
        issues.append("whole-project allocations did not decrease")
    return issues


def emit(data):
    notice("paired", {"digest": digest(data), "record": {k: v for k, v in data.items() if k != "pairs"}})
    for i, row in enumerate(data["pairs"]):
        notice(f"reading.{i}", row)


def restore(messages):
    data = {**messages["paired"]["record"],
            "pairs": [messages[f"reading.{i}"] for i in range(len(ORDER))]}
    need(digest(data) == messages["paired"]["digest"], "paired replay digest mismatch")
    return data


def compare_actual(targets, after):
    """Names, source digests and counts alone cannot identify changed proofs."""
    from bench.interfaces import compare
    _, base, rest = plan(after["build"]["edition"])
    old, new = (targets[k].path / ".lake/build/lib/lean" for k in ("original", "rewrite"))
    actual = compare(targets["rewrite"], old, new, base + rest)
    need(actual == after["interfaces"]["interfaces"],
         "actual compiled proof differences do not match the recorded comparison")
    return digest(actual)


def run(project, out, state, state_sha, reference, *, effects=False, library=False, exports=False, checker_pairs=False):
    from bench.projects import project_runs
    runs = project_runs()
    candidates = [case for case in runs.values() if case["build"]["recipe"] == state["recipe"]]
    need(len(candidates) == 1 and "interfaces" in candidates[0], "check both complete graphs first")
    after = candidates[0]
    before = runs[after["interfaces"]["reference_run"]]
    settings = protocol(before, after)
    original = read(reference / "state.json")
    original["state_sha256"] = sha(reference / "state.json")
    trial = {**state, "state_sha256": state_sha}
    published = bool(os.environ.get("GITHUB_RUN_ID"))
    for label, value, part in (("original", original, before), ("rewrite", trial, after)):
        verify_build(value)
        need(value["recipe"] == part["build"]["recipe"] and value["edition"] == project.name
             and value["complete"], "wrong checkpoint pair")
        if published:
            need((value["source_run"], value["state_sha256"]) ==
                 (settings[label]["run"], settings[label]["state_sha256"]), "wrong published objects")
    cache = reference / "objects.tar.zst"
    need(sha(cache) == original["objects_sha256"], "corrupt original objects")
    with tempfile.TemporaryDirectory(dir=out, ignore_cleanup_errors=True) as tmp, ExitStack() as checks:
        baseline = local_copy(project, Path(tmp))
        subprocess.run(["tar", "--zstd", "-xf", cache, ".lake/build/lib/lean"], cwd=baseline, check=True)
        targets = {s: RestoredProject(path, "Main", 18_000, expected(project.name, case))
                   for s, path, case in [("original", baseline, "original"),
                                         ("rewrite", project, state["recipe"])]}
        for target in targets.values():
            checks.callback(target.check_stable)
            target.require_resolution("Main", target.cached_olean, target.env, out)
        record = {"source_run": os.environ.get("GITHUB_RUN_ID"), "commit": os.environ.get("GITHUB_SHA"),
                  "protocol": settings, "build_run": settings["rewrite"]["run"],
                  "local_rebuild": not published, "recipe": state["recipe"],
                  "objects": {side: target.objects for side, target in targets.items()},
                  "edition": project.name, "probe_sha256": sha(targets["original"].probe)}
        if not published or library or effects:
            record["actual_interfaces_sha256"] = compare_actual(targets, after)
        if not published:
            record["local_inputs"] = {"original": original["state_sha256"], "rewrite": trial["state_sha256"]}
        if checker_pairs:
            from bench.checker_pairs import run as check_modules
            check_modules(out, record, targets, before, after)
            return
        if exports:
            from bench.export_pairs import run as measure_exports
            measure_exports(out, record, targets, before, after)
            return
        if library:
            from bench.bundles import run as package
            package(out, record, targets, before, after)
            return
        if effects:
            from bench.effects import run as diagnose
            diagnose(out, record, targets, before, after)
            return
        record["pairs"] = []
        for i, label in enumerate(ORDER):
            target = targets[label]
            row = replay_tree(target, tracked(project.name))
            row.update(edition=project.name, upstream=PIN["rev"],
                       recipe="original" if label == "original" else state["recipe"])
            for key in ("cache", "host", "lean", "pins"):
                need(row[key] == record.setdefault(key, row[key]), f"changed {key} during comparison")
            record["pairs"].append(summarize(row, label, settings))
            save(out / "paired.json", record)
            print(f"Checked graph {i+1} of {len(ORDER)} ({label})", flush=True)
    validate(record, before, after)
    emit(record)
