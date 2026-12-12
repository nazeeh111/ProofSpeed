"""Build all release tables and the offline report directly from the public receipts."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.cases import CASES, COHORT, HERE, ROOT
from bench.collect import digest
from bench.costs import CASES_TO_READ, validate as validate_costs
from bench.projects import comparisons
from proofspeed_cli.check import median_regression, regression
from proofspeed_cli.run import read

BASE = ROOT / "results"
GROUPS = {"development": "Development", "held_out": "Held out", "follow_up": "Large-file follow-up",
          "exploratory": "Exploratory", "transfer": "Transfer study"}
TRIALS = {"transfer": "Transfer", "transfer-layout": "Source compaction",
          "large": "Seven passes", "large-controls": "Controls", "large-retry": "Longer tool budget",
          "first-run": "First run", "recheck": "Recheck", "exploratory": "First run",
          "validation": "Validation", "search-retry": "Batched search", "golf": "Source compaction", "macos": "macOS", "geometry": "Geometry"}
PRETTY = {"amo": "At-most-one encodings", "binomial": "Binomial identities", "resolution": "Resolution",
          "arrangements": "Haridis arrangements", "counts": "Counts", "raft": "Raft", "fin": "Batteries Fin", "landauer": "Landauer",
          "cantor": "Cantor", "stones": "Stepping Stones"}
COMPARISONS = {"compiler": "ProofSpeed", "compact": "Layout only",
               "model": "Same-model refactor", "tryAtEachStep": "tryAtEachStep", "golf": "GRH layout tools"}
CHECKERS = {"lean": "Lean process", "export": "Lean export", "lean4lean": "Lean4Lean",
            "nanoda": "Nanoda", "leanchecker": "Lean from export", "lean4lean_files": "Lean4Lean by module"}
SPECS = {
    "kernel": ("ns", "Kernel replay", "lean", "kernel_ns"),
    "changed_kernel": ("ns", "Changed modules only", "lean", "changed_kernel_ns"),
    **{k: ("ns", label, k, "wall_ns") for k, label in CHECKERS.items()},
    "read": ("ns", "Read module", "lean", "read_ns"),
    "imports": ("ns", "Load replay imports", "lean", "import_ns"),
    "frontend": ("ns", "Elaborate commands¹", "frontend", "elaboration_ns"),
    "load": ("ns", "Load frontend imports¹", "frontend", "load_ns"),
    "compile": ("ns", "Compile process¹", "compile", "wall_ns"),
    **{k + "_rss": ("bytes_rss", label, k, "peak_rss_bytes") for k, label in CHECKERS.items()},
    "compile_rss": ("bytes_rss", "Compile process¹", "compile", "peak_rss_bytes"),
    "front_rss": ("bytes_rss", "Frontend process¹", "frontend.process", "peak_rss_bytes"),
    "alloc": ("count", "Kernel allocations", "lean", "kernel_allocations"),
    "changed_alloc": ("count", "Allocations in changed modules", "lean", "changed_kernel_allocations"),
    "unfolds": ("count", "Diagnostic unfolds", "", "unfolds"),
    "proofs": ("count", "Theorem value nodes", "", "theorem_nodes"),
    "values": ("count", "All value nodes", "", "value_nodes"),
    "types": ("count", "Type nodes", "", "type_nodes"),
    "lines": ("count", "Source lines", "source", "lines"),
    "bytes": ("bytes", "Source bytes", "source", "bytes"),
    "olean": ("bytes", "Module bytes", "source", "olean_bytes"),
    "dump": ("bytes", "Export bytes", "export", "bytes"),
    "decl": ("count", "Local declarations", "", "declarations"),
    "reachable": ("count", "Reachable constants", "", "closure_count"),
    "modules": ("count", "Replayed modules", "", "module_count"),
    "exported": ("count", "Export declarations", "", "export_count"),
    "audit": ("ns", "Audit after graph replay", "lean", "audit_ns"),
    "printer_errors": ("count", "Nanoda printer errors", "nanoda", "pretty_printer_errors"),
}


SPECS["lean4lean_files"] = ("ns", "Lean4Lean · process sum", "lean4lean_files", "wall_ns")
SPECS["lean4lean_changed"] = ("ns", "Lean4Lean · changed modules", "lean4lean_files", "changed_wall_ns")
SPECS["lean4lean_files_rss"] = ("bytes_rss", "Lean4Lean · largest peak", "lean4lean_files", "peak_rss_bytes")


def values(info, samples):
    out = {}
    for key, (_, _, source, field) in SPECS.items():
        seq = samples if source in CHECKERS else [info or {}]
        numbers = []
        for row in seq:
            obj = row
            for token in source.split(".") if source else []:
                obj = (obj or {}).get(token)
            if isinstance(obj, dict) and obj.get(field) is not None:
                if obj.get("exit_code", 0) != 0:
                    raise ValueError("failed measurement cannot count as success")
                x = obj[field]
                if type(x) is not int or x < 0:
                    raise ValueError(f"invalid metric {key}")
                numbers.append(x)
        if numbers and len(numbers) == len(seq):
            out[key] = numbers
    return out


def measure(rows):
    return median(rows) if rows else None


def ref(file, data):
    return {"record": file.relative_to(ROOT).as_posix(), "run": data.get("source_run")}


def control_reason(case, kind, obj, stage):
    """Use a repeated diagnostic only when it covers the same initial trial."""
    directory = "transfer-diagnostics" if case in COHORT["transfer"] else "diagnostics"
    path = BASE / directory / (case + ".json")
    if not path.exists():
        return "Stopped at " + stage
    doc = read(path)
    row = doc["trials"].get(kind)
    if not row or row["original_run"] != obj.get("source_run") or row["stage"] != stage:
        return "Stopped at " + stage
    if row["reason"] == "declaration set changed":
        return f"Declaration set changed ({row['removed']} removed, {row['added']} added)"
    return {"unsolved goals": "Unsolved goals on line " + str(row.get("line", "?")),
            "gains axiom": "A declaration gained an axiom",
            "contract mismatch": "Declaration mismatch with unchanged names"}.get(row["reason"], row["reason"])


def normal(file):
    obj = read(file)
    mac = file.parent.name == "macos"
    data = obj if mac else obj["data"]
    decision = data.get("decision")
    case = obj["case"] if mac else data["environment"]["case"]
    title = PRETTY.get(case, "OEIS " + case.upper())
    group = next(GROUPS[name] for name in GROUPS if case in COHORT[name])
    revision = TRIALS[file.parent.name]
    if mac:
        revision += f" · {decision['rounds']} rounds"
    common = {**ref(file, obj), "case": title, "group": group, "module": CASES[case]["module"],
              "version": data["environment"]["lean"], "revision": revision,
              "left": "Original", "right": "Candidate"}
    if not mac and data["environment"]["input"] != CASES[case]:
        raise ValueError(f"source specification differs for {file}")
    if decision and "sha256" in CASES[case] and decision["original"]["source"]["sha256"] != CASES[case]["sha256"]:
        raise ValueError(f"source digest differs for {file}")
    blocks = {}
    for k, block in data.get("blocks", {}).items():
        blocks[k] = block["measurements"]
        if digest(blocks[k]) != block["sha256"]:
            raise ValueError(f"corrupt measurement block {file} {k}")
    if mac:
        blocks = data["samples"]
    if decision:
        before, after = blocks.get("original", []), blocks.get("candidate", [])
        if decision["accepted"]:
            if len(before) < 3 or regression(before, after) or not (mac or data["package_check"]):
                raise ValueError(f"incomplete acceptance {file}")
        search = decision.get("search") or {}
        reasons = list(decision["reasons"])
        if search.get("failure"):
            reason = ("Partial search, completed " + str(search["completed_sites"]) + " sites"
                      if search["failure"] == "partial_search" else "Tactic search failed")
            reasons = [reason] + [r for r in reasons if r not in
                                                  ("discovery failed", "no applicable proof-body rewrite")]
        if not mac and not data.get("package_check"):
            reasons.append("Package check missing")
        if mac and data.get("packaging") == "failed":
            reasons.append("Packaging failed")
        if ((not mac and data.get("package_check") is None) or (mac and data.get("packaging") == "failed")):
            verdict = "Package failed"
        elif decision["accepted"]:
            verdict = "Accepted"
        else:
            verdict = "Original retained"
        changed = decision.get("changed", decision.get("contract", {}).get("changed", []))
        trace = {}
        if case in CASES_TO_READ and file.parent.name in ("first-run", "large", "transfer"):
            path = BASE / "source-costs" / (case + ".json")
            costs = read(path)
            validate_costs(costs, obj)
            spec = CASES[case]
            trace["sourceTrace"] = {
                "source": f"https://github.com/{spec['repo']}/blob/{spec['rev']}/{spec['source']}",
                "record": path.relative_to(ROOT).as_posix(),
                "rows": costs["profile"]["most_allocations"],
            }
        yield {**common, **trace, "method": COMPARISONS["compiler"], "status": verdict,
               "reasons": reasons, "changes": changed, "sites": search.get("sites"),
               "proposals": decision.get("proposals", len(decision.get("edits", []))),
               "A": values(decision["original"], before), "B": values(decision.get("candidate"), after)}
    for key in ["compact", "model", "tryAtEachStep", "golf"]:
        if key not in blocks:
            continue
        block = blocks[key]
        if ("sha256" in CASES[case] and
                block["original"]["source"]["sha256"] != CASES[case]["sha256"]):
            raise ValueError(f"different control input {file}")
        samples = block.get("samples", {})
        changed = block.get("contract", {}).get("changed", [])
        reasons = block.get("regressions", [])
        if block.get("stage"):
            reasons = [control_reason(case, key, obj, block["stage"])]
        if block.get("stage") == "tryAtEachStep":
            failed = block.get("failed_process") or {}
            budget = block.get("tool_seconds", 2400)
            if failed.get("exit_code") == -9 and failed.get("wall_ns", 0) >= budget * 10**9:
                reasons = [f"Tactic tool reached its {budget // 60}-minute time limit"]
        candidate = block.get("candidate")
        if key == "golf" and block.get("stage") == "layout_input":
            info = block["layout"]
            if (info["original"] != block["original"]["source"]["sha256"] or info["parser_errors"] < 1
                    or info["exit_code"] != 2 or candidate or samples or "candidate" in info):
                raise ValueError("invalid layout input rejection")
            reasons = ["Upstream parser rejected the input before compaction"]
        elif key == "golf":
            info = block["layout"]
            if info["original"] != block["original"]["source"]["sha256"]:
                raise ValueError("layout source mismatch")
            emitted = {"sha256": info["candidate"], "bytes": info["size"], "lines": info["lines"]}
            if not candidate:
                # Rejected source still has a known length. No checker or
                # term measurement is inferred from the normalized parse.
                candidate = {"source": emitted}
            elif any(candidate["source"][k] != v for k, v in emitted.items()):
                raise ValueError("layout output mismatch")
        yield {**common, "method": COMPARISONS[key], "status": block["status"].capitalize(),
               "reasons": reasons, "changes": changed,
               "A": values(block.get("original"), samples.get("original", [])),
               "B": values(candidate, samples.get("candidate", []))}


def grh(edition):
    """Combine module replay and closure subprocess fields without adding their times."""
    pack = edition["summary"]
    profile = {**pack, "source": pack["source_stats"], "declarations": pack["count"]}
    if pack.get("profile_failure"):
        profile = {"source": pack["source_stats"], "compile": pack["compile"]}
    samples = [{**row, **(row.get("closure") or {})} for row in edition["samples"]]
    return values(profile, samples)


def editions(scope):
    left = BASE / "grh" / f"grh-{scope}.json"
    right = BASE / "grh" / f"grh-compact-{scope}.json"
    if not left.exists() or not right.exists():
        return
    a, b = read(left), read(right)
    for module in sorted(set(a["data"]) & set(b["data"]), reverse=True):
        first, second = a["data"][module], b["data"][module]
        issues = []
        for label, block in [("Readable", first), ("Compact", second)]:
            s = block["summary"]
            for field in ("frontend_failure", "profile_failure"):
                if s.get(field):
                    issues.append(f"{label} {field} ({s[field]})")
            for sample in block["samples"]:
                for phase in ["lean", "lean4lean", "closure"]:
                    if sample.get(phase, {}).get("failed") or not sample.get(phase):
                        issues.append(f"{label} {phase} unavailable")
        yield {**ref(left, a), "other": right.relative_to(ROOT).as_posix(),
               "case": "GRH " + module.split(".")[-1], "module": module, "version": first["summary"]["lean"],
               "method": "Upstream editions", "group": "GRH", "revision": "Pinned pair",
               "status": "Partial" if issues else "Observed", "reasons": sorted(set(issues)),
               "left": "Readable", "right": "Compact", "changes": [], "A": grh(first), "B": grh(second),
               "hot": second["hot"][:2],
               "roots": [first["summary"]["root_count"], second["summary"]["root_count"]]}


def geometry():
    for path in sorted((BASE / "geometry").glob("*.json")):
        obj = read(path)
        data = obj["data"]
        if not data.get("decision"):
            continue
        rec = data["decision"]
        blocks = data["blocks"]
        for b in blocks.values():
            if digest(b["measurements"]) != b["sha256"]:
                raise ValueError("invalid geometry measurement")
        reasons = list(rec["reasons"])
        status = "Accepted" if rec["accepted"] else "Original retained"
        if rec["accepted"]:
            a, b = (blocks[k]["measurements"] for k in ["original", "candidate"])
            if len(a) < 3 or median_regression(a, b):
                raise ValueError("invalid geometry acceptance")
            if veto := regression(a, b):
                status = "Withheld"
                reasons = veto + ["Passed the original median test only"]
        yield {**ref(path, obj), "case": "GRH " + data["screen"]["module"].split(".")[-1],
               "module": data["screen"]["module"],
               "version": "4.35.0",
               "method": "Automatic" if rec["selected"] in ("ext", "lift") else "Supplied terms",
               "group": "GRH", "revision": {"ext": "Fields", "lift": "Fields and quotients",
                   "section": "Coordinates", "pullbacks": "Pullbacks", "combined": "Combined"}.get(
                       rec["selected"], rec["selected"]),
               "status": status, "reasons": reasons,
               "left": "Readable" if data["screen"]["edition"] == "grh" else "Compact",
               "right": "Candidate", "changes": (rec.get("contract") or {}).get("changed", []),
               "A": values(rec["original"], blocks.get("original", {}).get("measurements", [])),
               "B": values(rec.get("candidate"), blocks.get("candidate", {}).get("measurements", []))}


def catalog():
    out = []
    for folder in TRIALS:
        if folder == "geometry":
            continue
        for path in sorted((BASE / folder).glob("*.json")):
            out.extend(normal(path))
    out.extend(editions("sample"))
    out.extend(editions("full"))
    out.extend(geometry())
    for item, a, b in comparisons():
        out.append({**item, "A": values(*a), "B": values(*b)})
    keys = {(d["case"], d["revision"], d["method"]) for d in out}
    if len(keys) != len(out):
        raise ValueError("ambiguous report row")
    return out


def write_csv(records, target):
    with target.open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["case", "cohort", "module", "method", "revision", "lean", "decision", "reason",
                         "metric", "unit", "left", "left_n", "left_median", "left_min", "left_max",
                         "right", "right_n", "right_median", "right_min", "right_max", "record", "other"])
        for d in records:
            for k, (unit, *_) in SPECS.items():
                a, b = d["A"].get(k, []), d["B"].get(k, [])
                if not a and not b:
                    continue
                def fields(label, vals):
                    return [label, len(vals), measure(vals), min(vals, default=None), max(vals, default=None)]
                writer.writerow([d[k] for k in ("case", "group", "module", "method", "revision", "version", "status")]
                                + [" | ".join(d["reasons"]), k, unit, *fields(d["left"], a), *fields(d["right"], b),
                                   d["record"], d.get("other", d.get("second"))])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    data = catalog()
    write_csv(data, args.out / "measurements.csv")
    payload = json.dumps({"records": data, "fields": SPECS}, separators=(",", ":"), ensure_ascii=False)
    template = (HERE / "report.html").read_text()
    (args.out / "ProofSpeed.html").write_text(template.replace("/*RECEIPTS*/", payload.replace("<", "\\u003c")))
    print(f"{len(data)} comparisons. Output in {args.out}")


if __name__ == "__main__":
    main()
