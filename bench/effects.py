"""Diagnose every changed proof in a pair of complete builds.

Repeat each affected source compilation against its own unchanged parents
and require the resulting declaration table to match the stored build.
Read direct constant references from values, including implicit arguments.
"""
from __future__ import annotations

import os
from pathlib import Path

from bench.cases import ROOT
from bench.collect import digest
from bench.evidence import need
from bench.graph import expected, tracked
from bench.paired import protocol
from proofspeed_cli.check import FOUNDATIONS
from proofspeed_cli.compiler import profile
from proofspeed_cli.project import Project
from proofspeed_cli.run import save, sha
from proofspeed_cli.tree import counts


def references(p, names):
    extra = p.probe.parent.parent / "lib/lean"
    need((extra / "ProofSpeed.olean").is_file(), "missing probe library")
    env = dict(p.env, LEAN_PATH=str(extra) + os.pathsep + p.env["LEAN_PATH"])
    rows, _ = p.json("references", [p.bin / "lean", "--run", ROOT / "bench/References.lean",
                                    p.cached_olean, *names], env=env)
    return rows


def extract(decl, refs):
    diag = decl["diagnostic"]
    need(decl["kind"] == "theorem" and diag, "missing diagnostic recheck")
    return {"name": decl["name"], "line": (decl.get("span") or {}).get("line"),
            "owner_lines": decl["owner_lines"], "value_nodes": decl["value_nodes"],
            "direct": refs[decl["name"]], "axioms": sorted(decl["axioms"]),
            "allocations": diag["allocations"], "unfolds": diag["unfolds"],
            "top": [[r["constant"], r["count"]] for r in diag["reductions"][:4]]}


def measure(project, module, changes, names, work):
    root = project.path if isinstance(project, Project) else project
    p = Project(root, module, 3600, build=False)
    source = project if isinstance(project, Project) else p
    need(source.traced_source(module) == p.file, "unexpected source")
    refs = references(p, names)
    data, hit = profile(p, work, fresh=True)
    need(not hit and not data["baseline"]["changed"], "fresh recompile differs from stored proof")
    rows = {d["name"]: d for d in data["profile"]["declarations"]}
    return {"module": module, "source_sha256": data["source"]["sha256"],
            "repeat": data["baseline"], "checked": data["profile"]["count"],
            "compile": data["compile"],
            "frontend": {k: data["frontend"][k] for k in ("load_ns", "elaboration_ns")},
            "proofs": [extract(rows[n], refs) for n in changes]}


def validate(record, before, after):
    spec = protocol(before, after)
    need(record["protocol"] == spec and record["edition"] == spec["edition"] and
         record["recipe"] == spec["recipe"] and record["build_run"] == spec["rewrite"]["run"],
         "unrelated diagnostic comparison")
    names = tracked(spec["edition"])
    changes = after["interfaces"]["interfaces"]["changes"]
    if "inventory" in record:
        from bench.bundles import validate_inventory
        validate_inventory(record, record["inventory"], before, after)
    effects = record["effects"]
    need(sorted(effects) == ["original", "rewrite"], "missing diagnostic side")
    for label, part in (("original", before), ("rewrite", after)):
        sources = expected(spec["edition"], part["build"]["recipe"])
        need(sorted(effects[label]) == spec["focus"], "different diagnostic modules")
        for module, obj in effects[label].items():
            need(obj["module"] == module and obj["source_sha256"] == sources[module] and
                 obj["repeat"] == {"changed": [], "checked": changes[module]["checked"]} and
                 obj["checked"] == changes[module]["checked"] and obj["compile"]["exit_code"] == 0 and
                 obj["compile"]["wall_ns"] > 0 and obj["compile"]["peak_rss_bytes"] > 0 and
                 obj["frontend"]["load_ns"] > 0 and obj["frontend"]["elaboration_ns"] > 0,
                 "source or proof differs on repeat")
            need([p["name"] for p in obj["proofs"]] == changes[module]["changed"], "omitted proof")
            for row in obj["proofs"]:
                need(row["value_nodes"] > 0 and row["allocations"] > 0 and
                     set(row["axioms"]) <= set(FOUNDATIONS) and set(row["direct"]) <= set(names) and
                     all(isinstance(c, str) and n > 0 for c, n in row["top"]) and
                     sum(n for _, n in row["top"]) <= row["unfolds"], "invalid diagnostic receipt")
    for module in spec["focus"]:
        left, right = (effects[label][module] for label in ("original", "rewrite"))
        for a, b in zip(left["proofs"], right["proofs"], strict=True):
            need(set(b["axioms"]) <= set(a["axioms"]), "gained axiom in downstream proof")


def pages(record):
    data = {k: v for k, v in record.items() if k != "effects"}
    packets = {"effects": {"digest": digest(record), "record": data}}
    for side in ["original", "rewrite"]:
        for i, name in enumerate(record["protocol"]["focus"]):
            packets[f"{side}.{i}"] = record["effects"][side][name]
    return packets


def restore(messages):
    head = messages["effects"]
    record = dict(head["record"])
    record["effects"] = {side: {n: messages[f"{side}.{i}"]
                                  for i, n in enumerate(record["protocol"]["focus"])}
                         for side in ("original", "rewrite")}
    need(digest(record) == head["digest"], "diagnostics digest mismatch")
    return record


def run(out: Path, record, targets, before, after):
    from bench.bundles import inventory
    entries, indexed = inventory(record, targets, after)
    dest = out / "declarations.json"
    save(dest, entries)
    record["inventory"] = {"map_sha256": sha(dest), "counts": counts(entries), "indexed": indexed}
    del entries
    changes = after["interfaces"]["interfaces"]["changes"]
    names = tracked(record["edition"])
    record["effects"] = {"original": {}, "rewrite": {}}
    for module, entry in changes.items():
        for label, target in targets.items():
            record["effects"][label][module] = measure(
                target, module, entry["changed"], names, out / label)
            save(out / "effects.json", record)
            print("Recompiled and diagnosed", label, module, flush=True)
    validate(record, before, after)
