"""Run development and held-out benchmarks with matched checks and process scopes."""
from __future__ import annotations

import argparse
from copy import copy
import json
import os
from pathlib import Path
import platform
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.cases import CASES, COHORT, HERE, attribute, prepare
from proofspeed_cli.check import paired, public_roots, regression, tools
from proofspeed_cli.compiler import build_package, describe, inspect_source
from proofspeed_cli.inspect import measure_original
from proofspeed_cli.optimize import Edit, apply
from proofspeed_cli.package import unified
from proofspeed_cli.project import Project
from proofspeed_cli.run import Rejected, digest, read, save, sha

ENGINES = ["leanchecker", "lean4lean", "nanoda"]


def compact(source):
    """Layout-only control. Preserve all non-comment lines and their indentation."""
    lines = source.decode().splitlines(keepends=True)
    return "".join(line for line in lines if line.strip() and not line.lstrip().startswith("--")).encode()


def manual(case, source, profile):
    if case == "arrangements":
        replacements = read(HERE / "arrangements-refactor.json")
    elif case in COHORT["transfer"]:
        replacements = read(HERE / "transfer-refactors.json")[case]
    else:
        replacements = read(HERE / "refactors.json")[case]
    by_name = {d["name"]: d["span"] for d in profile["declarations"]}
    edits = []
    for name, term in replacements.items():
        span = by_name.get(name)
        if not span:
            raise Rejected("refactor", f"missing source span for {name}")
        edits.append(Edit(name, span["body_start"], span["body_end"], term, "manual", "one-shot"))
    return apply(source, edits)


def try_tools(project, source, profile, scratch, stats):
    executable = Path(os.environ["PROOFSPEED_TRY"]).resolve()
    raw = scratch / "suggestions.json"
    _, cost = project.run("tryAtEachStep", [executable, "exact?", project.file, "--outfile", raw])
    results = read(raw)
    stats.update(process=cost, suggestions=len(results), binary=sha(executable))
    lines = source.decode().splitlines(keepends=True)
    candidates = []
    spans = {d["name"]: d["span"] for d in profile["declarations"] if d.get("span")}
    for row in results:
        owner = row["parentName"]
        span = spans.get(owner)
        if not span or not row["goalIsProp"]:
            continue
        pos = row["startLine"] - 1
        if not 0 <= pos < len(lines):
            continue
        a = len(("".join(lines[:pos]) + lines[pos][:row["startCol"]]).encode())
        old = row["oldToEndOfBranch"].encode()
        b = a + len(old)
        if not (span["body_start"] <= a < b <= span["body_end"] and source[a:b] == old):
            continue
        match = re.search(r"(?m)^\s*(?:\[apply\]\s*)?(exact [^\n]+)$", row["message"])
        if not match or any(s in match[1] for s in ["sorry", "admit", "native_decide", "✝"]):
            continue
        candidates.append(Edit(owner, a, b, match[1], "exact?", "tryAtEachStep"))
    edits, end = [], 0
    # Earliest successful contiguous branch first. Never splice overlapping steps.
    for e in sorted(candidates, key=lambda x: (x.start, -x.end)):
        if e.start >= end:
            edits.append(e)
            end = e.end
    stats["applied"] = len(edits)
    if not edits:
        raise Rejected("no_suggestion", "no applicable suggestions")
    return apply(source, edits)


def small_profile(data):
    prof = data["profile"]
    rows = prof["declarations"]
    named = [d for d in rows if d["kind"] == "theorem"]
    return {"source": data["source"], "compile": data["compile"], "frontend": data["frontend"],
            "declarations": len(rows), "theorems": len(named), "closure_count": prof["closure_count"],
            "value_nodes": sum(d["value_nodes"] for d in rows),
            "theorem_nodes": sum(d["value_nodes"] for d in named),
            "type_nodes": sum(d["type_nodes"] for d in rows),
            "unfolds": sum(d["diagnostic"]["unfolds"] for d in named),
            "axioms": sorted({a for d in rows for a in d["axioms"]}),
            "consumer": data.get("downstream")}


def compressed_samples(samples):
    # The first digest and root list belong in the full artifact. Avoid repeating
    # large arrays of theorem names in inline job receipts.
    return [{k: {key: x for key, x in v.items() if key != "roots"}
             if isinstance(v, dict) else v for k, v in row.items()} for row in samples]


def variant(source, profile, path, project, case, kind, run, consumer, meta):
    if kind == "compact":
        data = compact(source)
    elif kind == "golf":
        from bench.golf import TOOL
        directory = Path(os.environ["PROOFSPEED_GOLF"])
        report = read(directory / (case + ".json"))
        if report["pin"] != TOOL or report["original"] != digest(source):
            raise Rejected("pin", "wrong layout tool or input")
        meta["layout"] = report
        if report.get("stage") == "layout_input":
            if report["exit_code"] != 2 or report["parser_errors"] < 1 or "candidate" in report:
                raise ValueError("ambiguous layout failure")
            raise Rejected("layout_input", "the upstream parser rejected the comment-stripped input")
        data = (directory / (case + ".lean")).read_bytes()
        if report["candidate"] != digest(data):
            raise Rejected("pin", "wrong layout output")
        if not report["normalized_parse"]:
            raise Rejected("parser", "layout tool rejected the normalized tree")
    elif kind == "model":
        data = manual(case, source, profile)
    elif kind == "tryAtEachStep":
        runner = project
        if "tool_seconds" in meta:
            runner = copy(project)
            runner.timeout = meta["tool_seconds"]
        data = try_tools(runner, source, profile, run, meta)
    else:
        raise ValueError(kind)
    path.write_text(unified(project.file.name, source, data))
    return project.compile(data, run / kind)


def announce(name, obj):
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    if len(text.encode()) <= 59000:
        print(f"::notice title=ProofSpeed {name}::" + text.replace("%", "%25"), flush=True)
    else:
        print("See artifact for", name, len(text.encode()), "bytes", flush=True)


def experiment(case, work, out, repeat, checkout_path=None, suite="all"):
    if suite == "try-retry" and case != "arrangements":
        raise ValueError("the time-budget follow-up covers only arrangements")
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    root, upstream = prepare(case, work, checkout_path)
    module = CASES[case]["module"]
    consumer = HERE / "consumers" / (case + ".lean")
    p = Project(root, module, 2400)
    paths = tools(p, ENGINES)
    stamp = {**describe(p), "case": case, "input": CASES[case],
             "commit": os.environ.get("GITHUB_SHA"), "workflow_run": os.environ.get("GITHUB_RUN_ID"),
             "kernel": platform.release(), "engine_sha256": {k: sha(v) for k, v in paths.items()}}
    passes = None
    if case in (COHORT["follow_up"] | COHORT["transfer"]):
        passes = ["share", "symmetry", "lemma", "decide", "certificate", "ext", "lift"]
        stamp["compiler_passes"] = passes
    save(out / "environment.json", stamp)
    announce("environment", stamp)
    package = out / "library"
    if suite not in {"baselines", "golf", "try-retry"}:
        report = build_package(p, package, work / "checkpoints", engines=ENGINES,
                               repeats=repeat, consumer=consumer, passes=passes)
        attribute(case, package, upstream)
        info = {"case": case, "accepted": report["accepted"], "reasons": report["reasons"],
                "original": small_profile(report["original"]), "edits": report["edits"],
                "affected": report["affected"], "changed": report.get("contract", {}).get("changed", []),
                "search": report.get("search"), "plan": report.get("plan"),
                "output_sha256": sha(package / p.rel.with_suffix(".lean")),
                "proposals": len(report.get("proposals", [])), "failure": report.get("failure")}
        if "candidate" in report:
            info["candidate"] = small_profile(report["candidate"])
        save(out / "decision.json", info)
        announce("decision", info)
        timed = report.get("samples", {})
        if not timed and public_roots(report["original"]["profile"]):
            # Keep the real cost of an unchanged input visible. Never duplicate
            # these rows as candidate timings or call them a paired comparison.
            fresh = measure_original(p, report["original"], work / "checkpoints", ENGINES, repeat)
            timed = {"original": fresh["samples"]}
        for name, samples in timed.items():
            data = compressed_samples(samples)
            save(out / (name + ".json"), data)
            announce(name, data)
        # Recheck the exported library through Lake's own build path.
        env = {k: v for k, v in p.env.items() if k != "LEAN_PATH"}
        _, cost = p.run("package", ["lake", "build"], cwd=package, env=env)
        log, imports = p.run("package-import", ["lake", "env", "lean", "proofspeed/Check.lean"],
                             cwd=package, env=env)
        checked = {"build": cost, "import": imports, "axioms": [s for s in log.splitlines() if "axioms" in s]}
        save(out / "package-check.json", checked)
        announce("package-check", checked)
    if suite == "compiler" or case not in (COHORT["held_out"] | COHORT["follow_up"] | COHORT["transfer"]):
        return
    # The baseline block has its own fresh copy of the original for paired comparisons.
    with tempfile.TemporaryDirectory(dir=work, ignore_cleanup_errors=True) as temp:
        run = Path(temp)
        source = p.file.read_bytes()
        base = p.compile(source, run / "baseline")
        original = inspect_source(p, base)
        original["downstream"] = p.downstream(base, consumer)
        profile = original["profile"]
        roots = public_roots(profile)
        controls = {"golf": ["golf"], "try-retry": ["tryAtEachStep"]}
        for kind in controls.get(suite, ["compact", "model", "tryAtEachStep"]):
            receipt = {"case": case, "kind": kind, "original": small_profile(original)}
            if suite == "try-retry":
                receipt["tool_seconds"] = 9600
            try:
                edit = variant(source, profile, out / (kind + ".diff"), p, case, kind, run,
                               consumer, receipt)
                receipt["contract"] = p.compare(base, edit)
                data = inspect_source(p, edit)
                data["downstream"] = p.downstream(edit, consumer)
                receipt["candidate"] = small_profile(data)
                if roots != public_roots(data["profile"]):
                    raise Rejected("contract", "changed public roots")
                pairs = paired(p, {"original": base, "candidate": edit}, roots, paths, repeat)
                receipt["regressions"] = regression(pairs["original"], pairs["candidate"])
                receipt["samples"] = {k: compressed_samples(v) for k, v in pairs.items()}
                receipt["status"] = "checked"
            except Rejected as exc:
                receipt.update(status="not applicable" if exc.stage in ("no_suggestion", "layout_input") else "rejected",
                               stage=exc.stage, failed_process=exc.metrics)
                print(str(exc)[-1000:], file=sys.stderr)
            save(out / (kind + ".json"), receipt)
            announce(kind, receipt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=CASES)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--checkout", type=Path)
    parser.add_argument("--repeat", type=int, default=5)
    parser.add_argument("--suite", choices=["all", "compiler", "baselines", "golf", "try-retry"], default="all")
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    try:
        experiment(args.case, args.work.resolve(), args.out.resolve(), args.repeat, args.checkout, args.suite)
    except Exception as exc:
        text = str(exc)[-1400:].replace("%", "%25").replace("\n", "%0A").replace("\r", "%0D")
        print(f"::error title=ProofSpeed failure::{text}", flush=True)
        raise
