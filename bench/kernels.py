"""Strict full-root export and local Lean4Lean checks for an already built project.

These use different process scopes. Nanoda rechecks reachable dependencies
from the five named statements. Lean4Lean replays each project module with
its imports available, including statements unused by the five roots.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import tempfile

from bench.collect import digest
from bench.evidence import need
from bench.graph import BASE, expected, verify_build, verify_graph
from bench.checkpoint import RestoredProject
from bench.receipts import notice
from bench.whole import PIN, plan
from proofspeed_cli.check import FOUNDATIONS, independent, tools
from proofspeed_cli.tree import local_receipt
from proofspeed_cli.project import Build
from proofspeed_cli.run import read, save, sha


def command_count(graph):
    return sum(row["replay_commands"] for row in graph["tree"]["modules"])


def replay_reference(state, state_sha):
    candidates = []
    for path in BASE.glob("*.json"):
        graph = read(path)
        if "tree" in graph and graph["build_run"] == state["source_run"]:
            need(graph["build_state_sha256"] == state_sha and graph["recipe"] == state["recipe"]
                 and graph["edition"] == state["edition"], "different graph input")
            verify_graph(graph)
            candidates.append(graph)
    need(len(candidates) > 0 and len({command_count(r) for r in candidates}) == 1,
         "record the matching stock graph replay first")
    return min(candidates, key=lambda g: int(g["source_run"]))


def check_time(row):
    need(row["wall_ns"] > 0 and row["peak_rss_bytes"] > 0 and row["exit_code"] == 0,
         "missing independent process measurement")


def validate(record, state, folder, *, reference=None):
    verify_build(state)
    need(record["kernel"] in ("nanoda", "lean4lean") and
         state["complete"] and state["recipe"] != "base", "incomplete kernel experiment")
    need((record["edition"], record["recipe"], record["upstream"], record["build_run"]) ==
         (state["edition"], state["recipe"], state["upstream"], state["source_run"]),
         "unrelated independent replay")
    need(state["state_sha256"] == record["build_state_sha256"] and
         re.fullmatch("[0-9a-f]{64}", record["binary_sha256"]), "inconsistent tool or build")
    data = record["result"]
    need(("partitions" in record) == (record.get("scope") == "per-module"), "ambiguous checker scope")
    if "partitions" in record:
        need(record["kernel"] == "lean4lean" and "objects" in record, "unexpected module checker")
    if record["kernel"] == "nanoda":
        exported, checked = data["export"], data["nanoda"]
        check_time(exported)
        check_time(checked)
        need(checked["accepted"] is True and checked["pretty_printer_errors"] == 0 and
             checked["axioms"] == exported["axioms"] == sorted(
                 {a for group in state["main"]["axioms"].values() for a in group}) and
             set(checked["axioms"]) <= set(FOUNDATIONS), "axiom receipt differs from root consumer")
        need(exported["roots"] == PIN["roots"] and
             checked["declarations"] == exported["declaration_count"] >= exported["theorem_count"] >= len(PIN["roots"])
             and re.fullmatch("[0-9a-f]{64}", exported["sha256"]) and exported["bytes"] > 0,
             "incomplete rooted export")
    else:
        check_time(data)
        graph = reference if reference is not None else read(folder / (str(record["graph_run"]) + ".json"))
        verify_graph(graph)
        if record.get("scope") == "per-module":
            from bench.module_checks import validate as check_files
            check_files(record, graph)
        modules, _, _ = plan(state["edition"])
        need(graph["build_state_sha256"] == state["state_sha256"] and
             graph["build_run"] == state["source_run"] and graph["edition"] == state["edition"] and
             graph["source_run"] == record["graph_run"] and graph["recipe"] == state["recipe"] and
             data["declarations"] == command_count(graph) and data["modules"] == len(modules) and
             data["modules_sha256"] == digest(sorted(modules)), "independent coverage mismatch")


def check(project: Path, out, state, state_sha, kernel, *, graph=None):
    pinned = {**state, "state_sha256": state_sha}
    verify_build(pinned)
    target = RestoredProject(project, "Main", 18000, expected(state["edition"], state["recipe"]))
    diagnose = kernel == "lean4lean-scan"
    per_file = diagnose or kernel == "lean4lean-files"
    if per_file:
        kernel = "lean4lean"
    binary = tools(target, [kernel])[kernel]
    record = {"upstream": PIN["rev"], "build_run": state["source_run"],
              "edition": state["edition"], "recipe": state["recipe"], "kernel": kernel,
              "source_run": os.environ.get("GITHUB_RUN_ID"), "commit": os.environ.get("GITHUB_SHA"),
              "binary_sha256": sha(binary), "build_state_sha256": state_sha}
    target.require_resolution("Main", target.cached_olean, target.env, out)
    local = None
    if kernel == "nanoda":
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            obj = Build(Path(tmp), target.file, target.cached_olean, target.env, {})
            record["result"] = independent(target, obj, PIN["roots"], {"nanoda": binary})
    elif kernel == "lean4lean":
        local = read(graph) if graph else replay_reference(state, state_sha)
        verify_graph(local)
        need(local["build_state_sha256"] == state_sha and local["build_run"] == state["source_run"]
             and local["recipe"] == state["recipe"] and local["edition"] == state["edition"],
             "different local graph input")
        record["graph_run"] = local["source_run"]
        if per_file:
            from bench.module_checks import run as individual
            record["objects"] = target.objects
            if diagnose:
                from bench.checker_scan import scan
                scan(target, binary, local, record, out)
            else:
                individual(target, binary, local, record, out)
            return
        modules, _, _ = plan(state["edition"])
        prefixes = sorted({name.split(".")[0] for name in modules})
        output, process = target.run("lean4lean", [binary, "--verbose", *prefixes])
        record["result"] = {**process, **local_receipt(output, modules, command_count(local))}
    target.check_stable()
    record["objects"] = target.objects
    validate(record, pinned, BASE, reference=local)
    save(out / "independent.json", record)
    notice("independent", {"digest": digest(record), "record": record})
