"""Compilation orchestration. All transformations are speculative."""
from __future__ import annotations

from dataclasses import asdict
import json
import os
from pathlib import Path
import platform
import tempfile
import time

from . import __version__
from .check import check_changed_export, paired, public_roots, regression, required_checkers, tools
from .optimize import affected, annotate, apply, check_hint_ranges, hinted, proposals
from .package import emit
from .project import Project, path_entry
from .plan import plan
from .search import search
from .run import Rejected, digest, read, save, sha


def describe(project):
    return dict(schema=1, proofspeed=__version__, module=project.module,
                lean=project.version, pins=project.pin_hashes,
                host=dict(system=platform.system(), machine=platform.machine(),
                          cpu_count=os.cpu_count(), python=platform.python_version()),
                cache=dict(imports="prebuilt", process="fresh", page_cache="uncontrolled",
                           threads=1, checkpoint="not used for acceptance"),
                performance_guard="median-and-paired-v1")


def inspect_source(project, build, *, definitions=False):
    frontend, frontend_cost = project.source_profile(build.source)
    if not isinstance(frontend.get("declaration_locations"), list):
        raise Rejected("probe", "source locations missing. Rebuild with 'lake build proofspeedProbe' "
                       "and check PROOFSPEED_PROBE")
    data = annotate(project.profile(build, definitions=definitions), frontend)
    # Noneditable equation statements are still useful source anchors. Keep
    # them out of owner scoring, selection and all replacement ranges.
    places = {d["name"]: d for d in frontend.pop("declaration_locations")}
    for row in data["declarations"]:
        place = places.get(row["name"])
        if not row["span"] and place:
            key = "definition_location" if row["kind"] == "definition" else "statement_location"
            row[key] = place
    frontend.pop("spans")
    return dict(profile=data, source=build.stats(), compile=build.compile,
                frontend={**frontend, "process": frontend_cost})


def profile_digest(data):
    """Check for damage to a cached diagnostic, independently of the input key."""
    return digest(json.dumps(data, sort_keys=True, separators=(",", ":")).encode())


def cached_profile(path, inputs):
    try:
        data = read(path)
    except (FileNotFoundError, ValueError, RecursionError):
        return None
    if not isinstance(data, dict) or data.get("inputs") != inputs or data.get("proofspeed") != __version__:
        return None
    expected = data.pop("checkpoint_sha256", None)
    if expected and expected == profile_digest(data):
        return data
    return None


def profile(project: Project, work: Path, *, fresh=False, definitions=False):
    key, inputs = project.fingerprint()
    if definitions:
        inputs = {**inputs, "definitions": True}
        key = profile_digest(inputs)
    checkpoint = work / "profiles" / (key + ".json")
    if checkpoint.is_symlink():
        raise Rejected("checkpoint", "refusing a symbolic link in the profile cache")
    if not fresh and inputs["trace"] and inputs["objects"]:
        data = cached_profile(checkpoint, inputs)
        if data is not None:
            return data, True
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work, ignore_cleanup_errors=True) as tmp:
        build = project.compile(project.file.read_bytes(), Path(tmp) / "original")
        reference, _ = project.json("baseline", [project.probe, "compare",
                                                   project.cached_olean, build.olean])
        if reference["changed"]:
            raise Rejected("baseline", "profile and Lake build differ")
        data = {**describe(project), **inspect_source(project, build, definitions=definitions), "inputs": inputs,
                "baseline": reference}
        save(checkpoint, {**data, "checkpoint_sha256": profile_digest(data)})
    return data, False


def explain(data, limit=8):
    rows = [r for r in data["profile"]["declarations"] if r["diagnostic"]]
    for r in sorted(rows, key=lambda d: -d["diagnostic"]["allocations"])[:limit]:
        diag = r["diagnostic"]
        top = ", ".join(f"{i['constant']} × {i['count']}" for i in diag["reductions"][:4])
        where = r.get("span") or r.get("statement_location") or r.get("definition_location") or {}
        lines = r.get("owner_lines") or [where.get("line", "?")]
        loc = ", ".join("L" + str(line) for line in lines)
        print(f"  {r['name']}  {loc}  {diag['allocations']:,} allocations"
              f"  {r['value_nodes']} nodes  {diag['unfolds']:,} unfolds  {top}")


def declaration_map(report):
    original = report["original"]["profile"]["declarations"]
    new = (report["candidate"] if report["accepted"] else report["original"])["profile"]
    dest = {d["name"]: d for d in new["declarations"]}
    rules = {e["name"]: e["rule"] for e in report["edits"]}
    out = []
    for d in original:
        name = d["name"]
        changed = report["accepted"] and name in report["contract"]["changed"]
        out.append(dict(name=name, output=name, module=report["module"], kind=d["kind"],
                        universes=d["universes"], type_hash=d["type_hash"],
                        axioms_before=d["axioms"], axioms_after=dest[name]["axioms"],
                        dependencies_before=d["local_dependencies"],
                        dependencies_after=dest[name]["local_dependencies"],
                        source=d.get("span"), emitted_source=dest[name].get("span"),
                        owners=d.get("owners", []), changed=changed,
                        rule=(rules.get(name) or next((rules[o] for o in d.get("owners", []) if o in rules), None))
                        if changed else None,
                        original_nodes=d["value_nodes"], emitted_nodes=dest[name]["value_nodes"],
                        kernel_replayed=d["kernel_replayed"]))
    return out


def build_package(project: Project, destination: Path, work: Path, *, engines,
                  repeats, consumer=None, only=None, passes=None, hints=None):
    path_entry(work.resolve())
    path_entry(destination.resolve())
    if destination.exists() or destination.is_symlink():
        raise Rejected("output", f"choose a new output path, {destination} exists")
    data = project.file.read_bytes()
    work.mkdir(parents=True, exist_ok=True)
    report = describe(project)
    report.update(accepted=False, reasons=[], edits=[], rounds=repeats, policy={
        "min_kernel_gain": 0.05, "require_lower_kernel_allocations": True,
        "time_tolerance": {"relative": 0.10, "absolute_ns": 5000000},
        "rss_tolerance": {"relative": 0.05, "absolute_bytes": 1048576}})
    with tempfile.TemporaryDirectory(dir=work, ignore_cleanup_errors=True) as temp:
        run = Path(temp)
        journal = work / ("run-" + str(time.time_ns()) + ".json")
        print(f"Checking original {project.module}", flush=True)
        original = project.compile(data, run / "original")
        reference, _ = project.json("baseline", [project.probe, "compare",
                                                   project.cached_olean, original.olean])
        if reference["changed"]:
            raise Rejected("baseline", "recompiled module differs from the pinned Lake build")
        report["baseline"] = reference
        report["original"] = inspect_source(project, original)
        report["original"]["downstream"] = project.downstream(original, consumer)
        profile = report["original"]["profile"]
        roots = public_roots(profile)
        save(journal, report)
        if hints is not None:
            try:
                edits = hinted(data, profile, hints)
            except Rejected as exc:
                # Do not elaborate a forbidden term, or serialize it into a public report.
                edits = []
                report["failure"] = {"stage": exc.stage, "metrics": None}
                report["reasons"].append("rejected proof hints")
                print(str(exc), flush=True)
        else:
            edits = proposals(data, profile, only=only, passes=passes)
        if hints is None and (not passes or "certificate" in passes):
            extra, report["search"] = search(project, data, profile, run / "discovery",
                                             {e.name for e in edits}, only)
            edits += extra
        report["proposals"] = [asdict(edit) for edit in edits]
        report["edits"] = report["proposals"]
        report["affected"] = affected(profile, {x.name for x in edits})
        candidate = apply(data, edits)
        if not edits:
            if not report["reasons"]:
                failure = report.get("search", {}).get("failure")
                reason = {"search": "discovery failed", "partial_search": "incomplete discovery, no matches"}.get(
                    failure, "no applicable proof-body rewrite")
                report["reasons"].append(reason)
        else:
            try:
                print(f"Testing {len(edits)} rewrites in {len(report['affected'])} declarations", flush=True)
                paths = tools(project, required_checkers(engines))
                report["checkers"] = {n: sha(p) for n, p in paths.items()}
                edits, result, report["plan"] = plan(project, data, original, profile, edits, run)
                report["edits"] = [asdict(edit) for edit in edits]
                if not result:
                    raise Rejected("contract", "no group passed the structural and kernel checks")
                built, report["contract"], report["affected"] = result
                candidate = apply(data, edits)
                if built.source.read_bytes() != candidate:
                    raise Rejected("contract", "compiled source changed")
                report["candidate"] = inspect_source(project, built)
                check_hint_ranges(edits, report["candidate"]["profile"])
                if public_roots(report["candidate"]["profile"]) != roots:
                    raise Rejected("contract", "changed public theorem roots")
                report["candidate"]["downstream"] = project.downstream(built, consumer)
                save(journal, report)
                print(f"Replaying {len(roots)} roots in {repeats} fresh-process pairs", flush=True)

                def checkpoint(samples):
                    report["samples"] = samples
                    save(journal, report)
                samples = paired(project, {"original": original, "candidate": built}, roots,
                                 paths, repeats, checkpoint)
                check_changed_export(samples)
                if repeats < 3:
                    report["reasons"].append("at least three fresh pairs are required to emit a change")
                report["reasons"] += regression(samples["original"], samples["candidate"])
                report["accepted"] = not report["reasons"]
            except Rejected as exc:
                report["reasons"].append(f"{exc.stage} rejected the candidate")
                report["failure"] = {"stage": exc.stage, "metrics": exc.metrics}
                print(str(exc), flush=True)
        publish(project, report, data, candidate, destination,
                built if report["accepted"] else original, original, consumer, journal)
    return report


def publish(project, report, data, candidate, destination, selected, original, consumer, journal):
    """A journal may report acceptance only after the checked package is published."""
    def checkpoint(state):
        pending = {**report, "accepted": False, "publication": state}
        pending["declarations"] = declaration_map(pending)
        save(journal, pending)

    checkpoint("staging")
    try:
        report["declarations"] = declaration_map(report)
        try:
            output = candidate if report["accepted"] else data
            emit(project, report, data, output, destination, selected, consumer)
        except Rejected as exc:
            if not report["accepted"]:
                raise
            report["accepted"] = False
            report["reasons"].append(f"{exc.stage} failed while verifying the emitted package")
            report["declarations"] = declaration_map(report)
            checkpoint("fallback")
            print(str(exc), flush=True)
            emit(project, report, data, data, destination, original, consumer)
    except BaseException as exc:
        report["accepted"] = False
        report.pop("staged", None)
        report["reasons"].append(f"publication failed ({getattr(exc, 'stage', type(exc).__name__)})")
        checkpoint("failed")
        raise
    save(journal, {**report, "publication": "published"})
