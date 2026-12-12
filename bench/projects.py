"""Join stock and independent measurements only on the same completed build."""
from __future__ import annotations

import re

from bench.cases import ROOT
from bench.evidence import need
from bench.geometry.rebuild import recipe
from bench.graph import BASE, check_link
from proofspeed_cli.run import read


def project_runs(folder=BASE):
    """The key for a graph is a build identity, never a similar file name."""
    records = {}
    for path in sorted(folder.glob("*.json")):
        item = read(path)
        need(path.stem == item["source_run"], "reported workflow differs from filename")
        check_link(item, folder)
        records[path.stem] = item
    result = {run: {"build": r} for run, r in records.items()
              if r.get("complete") and r["recipe"] != "base"}
    for record in records.values():
        if "build_run" not in record:
            continue
        part = next((k for k in ("pairs", "effects", "library", "export_pairs", "interfaces") if k in record), record.get("kernel", "graph"))
        case = result[record["build_run"]]
        need(part not in case, "ambiguous repetition of a full project experiment")
        case[part] = record
    bindings = {}
    for r in records.values():
        if "objects" not in r:
            continue
        direct = "protocol" not in r
        inputs = [(r["build_run"], r["objects"])] if direct else [
            (r["protocol"][side]["run"], r["objects"][side]) for side in ("original", "rewrite")]
        for run, obj in inputs:
            n = result[run]["build"]["total"]
            need(obj["modules"] == n and n <= obj["parts"] <= 3*n and obj["bytes"] > 0 and
                 re.fullmatch("[0-9a-f]{64}", obj["parts_sha256"]) and
                 obj == bindings.setdefault(run, obj), "different compiled object parts for one checkpoint")
    for item in result.values():
        if "interfaces" not in item:
            continue
        before = result[item["interfaces"]["reference_run"]]
        counts = item["interfaces"]["interfaces"]["counts"]
        for side in [before, item]:
            if "graph" in side:
                modules = side["graph"]["tree"]["modules"]
                need([row["count"] for row in sorted(modules, key=lambda r: r["module"])] == counts,
                     "declaration totals do not match the kernel graph")
    return result


def run_index(runs):
    return {run: {"edition": parts["build"]["edition"], "recipe": parts["build"]["recipe"],
                  "receipts": {k: value["source_run"] for k, value in parts.items()}}
            for run, parts in runs.items()}


def source_size(build):
    total = read(ROOT / "results/grh/sources.json")["editions"][build["edition"]]["totals"]
    size = {k: total[k] for k in ["bytes", "lines"]}
    if build["recipe"] != "original":
        d = recipe(build["recipe"])[1]["data"]["decision"]
        for key in size:
            size[key] += d["candidate"]["source"][key] - d["original"]["source"][key]
    return size


def observation(parts):
    graph = parts["graph"]
    tree = graph["tree"]
    info = {"source": source_size(parts["build"]), "declarations": tree["count"],
            "closure_count": tree["closure_count"], "module_count": len(tree["modules"])}
    sample = {"lean": {**graph["process"], **tree}}
    if "lean4lean" in parts:
        sample["lean4lean"] = parts["lean4lean"]["result"]
    if "nanoda" in parts:
        sample.update(parts["nanoda"]["result"])
        info["export_count"] = sample["nanoda"]["declarations"]
    return info, [sample]


def complete_pairs(runs):
    """One observation per process and build, with no performance verdict."""
    original = {p["build"]["edition"]: p for p in runs.values()
                if p["build"]["recipe"] == "original" and "graph" in p}
    if "grh" in original and "grh-compact" in original:
        yield original["grh"], original["grh-compact"], True
    for item in runs.values():
        if "interfaces" in item and "graph" in item:
            reference = runs[item["interfaces"]["reference_run"]]
            if "graph" in reference:
                yield reference, item, False


def comparisons():
    def path(entry):
        return "results/downstream/" + entry["source_run"] + ".json"

    for a, b, editions in complete_pairs(project_runs()):
        left = a["build"]
        right = b["build"]
        changed = b.get("interfaces", {}).get("interfaces", {}).get("changes", {})
        issues = []
        for engine in ("nanoda", "lean4lean"):
            if engine not in a or engine not in b:
                issues.append(f"Missing {engine} measurement")
        ed = "Compact" if left["edition"] == "grh-compact" else "Readable"
        extra = {side: {label: path(r) for label, r in parts.items() if label != "graph"}
                 for side, parts in [("A", a), ("B", b)]}
        fields = {"case": "GRH project", "group": "GRH", "module": "Main · local import graph",
                "method": "Upstream editions" if editions else "Complete builds",
                "revision": "Both editions" if editions else ed + " · " + right["recipe"].rsplit("-", 1)[1],
                "version": "4.35.0", "status": "Partial" if issues else "Observed",
                "left": "Readable" if editions else "Original", "right": "Compact" if editions else "Rewrite",
                "reasons": issues, "changes": [n for change in changed.values() for n in change["changed"]],
                "record": path(a["graph"]), "second": path(b["graph"]), "whole": True,
                "modules": [left["total"], right["total"]], "extra": extra,
                "run": a["graph"]["source_run"]}
        yield fields, observation(a), observation(b)
        if editions or "pairs" not in b:
            continue
        pairs = b["pairs"]
        labels = {**fields, "method": "Paired graph replay", "same_host": True,
                  "status": "Observed", "reasons": [], "record": path(pairs),
                  "second": path(b["interfaces"]), "run": pairs["source_run"],
                  "focus": len(pairs["protocol"]["focus"]),
                  "extra": {"A": {"graph": path(a["graph"])}, "B": {"graph": path(b["graph"])}}}
        yield labels, paired_observation(a, pairs, "original"), paired_observation(b, pairs, "rewrite")


def paired_observation(parts, paired, label):
    info = observation(parts)[0]
    info.pop("export_count", None)
    rows = []
    for row in paired["pairs"]:
        if row["side"] != label:
            continue
        cost = {k: row[k] for k in ("kernel_ns", "kernel_allocations", "audit_ns", "import_ns", "read_ns")}
        for key in ("kernel_ns", "kernel_allocations"):
            cost["changed_" + key] = sum(item[key] for item in row["focus"].values())
        rows.append({"lean": {**cost, **row["process"]}})
    return info, rows
