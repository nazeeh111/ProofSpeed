"""Join stock and independent measurements only on the same completed build."""
from __future__ import annotations

import re

from bench.cases import ROOT
from bench.checker_pairs import slowdowns as checker_slowdowns
from bench.evidence import need
from bench.export_pairs import slowdowns as export_slowdowns
from bench.geometry.rebuild import recipe
from bench.graph import BASE, check_link
from bench.paired import slowdowns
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
        part = next((k for k in ("pairs", "effects", "library", "export_pairs", "checker_pairs", "checker_partial", "interfaces") if k in record), record.get("kernel", "graph"))
        if record.get("scope") == "per-module":
            part = "lean4lean_files"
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
            need(not ("checker_pairs" in item and "checker_partial" in item), "duplicate checker comparison")
            trial = item.get("checker_pairs") or item.get("checker_partial")
            if trial and "lean4lean_files" in side:
                need(trial["binary_sha256"] == side["lean4lean_files"]["binary_sha256"],
                     "different Lean4Lean executable for the same build")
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


def inventory_source(parts):
    """Return the recorded map whether or not a source archive was approved."""
    if "library" in parts:
        return parts["library"], parts["library"]["library"]
    if "inventory" in parts.get("effects", {}):
        return parts["effects"], parts["effects"]["inventory"]
    return None


def term_sizes(runs):
    result = {}
    for entry in runs.values():
        indexed = inventory_source(entry)
        if indexed is None:
            continue
        counts = indexed[1]["counts"]
        for which, prefix in (("reference_run", "original_"), ("build_run", "")):
            run = entry["interfaces"][which]
            size = {k: counts[prefix + k] for k in ("theorem_nodes", "value_nodes")}
            need(result.setdefault(run, size) == size, "inconsistent expression counts")
    return result


def observation(parts, sizes=None):
    graph = parts["graph"]
    tree = graph["tree"]
    info = {"source": source_size(parts["build"]), "declarations": tree["count"],
            "closure_count": tree["closure_count"], "module_count": len(tree["modules"])}
    info.update((sizes or {}).get(parts["build"]["source_run"], {}))
    sample = {"lean": {**graph["process"], **tree}}
    if "lean4lean" in parts:
        sample["lean4lean"] = parts["lean4lean"]["result"]
    if "lean4lean_files" in parts:
        sample["lean4lean_files"] = parts["lean4lean_files"]["result"]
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

    runs = project_runs()
    sizes = term_sizes(runs)
    for a, b, editions in complete_pairs(runs):
        left = a["build"]
        right = b["build"]
        changed = b.get("interfaces", {}).get("interfaces", {}).get("changes", {})
        issues = []
        if "nanoda" not in a or "nanoda" not in b:
            issues.append("Missing Nanoda measurement")
        if not ({"lean4lean", "lean4lean_files"} & a.keys() & b.keys()):
            issues.append("Missing comparable Lean4Lean measurement")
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
        yield fields, observation(a, sizes), observation(b, sizes)
        if not editions and ("checker_pairs" in b or "checker_partial" in b):
            trial = b.get("checker_pairs") or b["checker_partial"]
            issues = checker_slowdowns(trial)
            labels = {**fields, "method": "Paired Lean4Lean", "paired_modules": True,
                      "status": "Flagged" if issues else "Observed", "reasons": issues,
                      "record": path(trial), "second": path(b["interfaces"]), "run": trial["source_run"],
                      "focus": len(trial["protocol"]["focus"]),
                      "extra": {"A": {"graph": path(a["graph"])}, "B": {"graph": path(b["graph"])}}}
            if "checker_partial" in trial:
                covered = trial["checker_partial"][0]["modules"]
                labels.update(module=f"Main · {covered} of {left['total']} modules", modules=[covered, covered],
                              partial_scope=f"{covered} of {left['total']} modules")
            yield labels, checker_observation(trial, "original"), checker_observation(trial, "rewrite")
        if not editions and "export_pairs" in b:
            trial = b["export_pairs"]
            issues = export_slowdowns(trial)
            labels = {**fields, "module": "Main · five-root closure", "method": "Paired Nanoda",
                      "independent_pairs": True, "status": "Flagged" if issues else "Observed",
                      "reasons": issues, "record": path(trial), "second": path(b["interfaces"]),
                      "run": trial["source_run"], "extra": {"A": {"Nanoda": path(a["nanoda"])},
                                                           "B": {"Nanoda": path(b["nanoda"])}}}
            def rooted(side, trial=trial):
                samples = [r["result"] for r in trial["export_pairs"] if r["side"] == side]
                return {"export_count": samples[0]["nanoda"]["declarations"]}, samples
            yield labels, rooted("original"), rooted("rewrite")
        if editions or "pairs" not in b:
            continue
        pairs = b["pairs"]
        issues = slowdowns(pairs)
        labels = {**fields, "method": "Paired graph replay", "same_host": True,
                  "status": "Flagged" if issues else "Observed", "reasons": issues, "record": path(pairs),
                  "second": path(b["interfaces"]), "run": pairs["source_run"],
                  "focus": len(pairs["protocol"]["focus"]),
                  "extra": {"A": {"graph": path(a["graph"])}, "B": {"graph": path(b["graph"])}}}
        yield labels, paired_observation(a, pairs, "original", sizes), paired_observation(b, pairs, "rewrite", sizes)


def paired_observation(parts, paired, label, sizes=None):
    info = observation(parts, sizes)[0]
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

def checker_observation(record, side):
    focus = set(record["protocol"]["focus"])
    readings = []
    for row in record.get("checker_pairs") or record["checker_partial"]:
        if row["side"] != side:
            continue
        selected = [r for w in record["workers"] for pair in w["rounds"][row["round"] - 1]
                    for r in pair if r["side"] == side and r["module"] in focus]
        need(len(selected) == len(focus), "incomplete affected-module subtotal")
        subtotal = sum(r["wall_ns"] for r in selected)
        readings.append({"lean4lean_files": {**row, "changed_wall_ns": subtotal}})
    return {"module_count": readings[0]["lean4lean_files"]["modules"]}, readings
