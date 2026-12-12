"""Read-only explanations and incremental profiling across Lake modules."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from statistics import median
import tempfile

from .check import FOUNDATIONS, paired, public_roots, tools
from .compiler import describe, profile
from .package import package_files
from .project import Build, Project
from .run import Rejected, save, sha, write_report


def replay_tree(project, trace=(), *, declarations=False):
    """Load the external environment once, then replay each local file once."""
    home = project.path / ".lake/build/lib/lean"
    mode = "index" if declarations else "tree"
    data, process = project.json("tree", [project.probe, mode, home, project.module, *trace])
    rows = data["modules"]
    order = [r["module"] for r in rows]
    if (not order or order[-1] != project.module or data["root"] != project.module
            or set(trace) != set(data.get("used_by", {}))
            or len(set(order)) != len(rows) or not set(data["axioms"]) <= set(FOUNDATIONS)):
        raise Rejected("tree", "inconsistent replay scope")
    for key in ("kernel_ns", "kernel_allocations", "replayed", "count"):
        if data[key] != sum(row[key] for row in rows):
            raise Rejected("tree", f"inconsistent {key} total")
    if declarations:
        catalog = data["declarations"]
        if set(catalog) != set(order):
            raise Rejected("tree", "declaration inventory differs from the graph")
        for row in rows:
            members = catalog[row["module"]]
            names = {entry["name"] for entry in members}
            if len(names) != len(members) or len(members) != row["count"]:
                raise Rejected("tree", "incomplete or ambiguous declaration inventory")
            logical = [entry for entry in members if entry["kernel_replayed"]]
            if len(logical) != row["replayed"] or any(
                    not set(entry["axioms"]) <= set(FOUNDATIONS) for entry in logical):
                raise Rejected("tree", "inconsistent per-declaration audit")
    for row in rows:
        source = project.traced_source(row["module"])
        row["source_sha256"] = sha(source)
    report = describe(project)
    report["cache"]["imports"] = "external imports prebuilt, local objects replayed"
    return {**report, "tree": data, "process": process}


def measure_original(project: Project, data, work, engines, repeat):
    """Measure fresh checker processes against the pinned object's public roots."""
    paths = tools(project, engines)
    roots = public_roots(data["profile"])
    if not roots:
        raise Rejected("export", "no public theorem roots to replay")
    costs = {"checkers": {k: sha(v) for k, v in paths.items()}, "roots": roots}
    with tempfile.TemporaryDirectory(dir=work, ignore_cleanup_errors=True) as tmp:
        build = Build(Path(tmp), project.file, project.cached_olean, project.env, {})
        project.require_resolution(project.module, build.olean, build.env, build.home)
        def checkpoint(rows):
            costs["samples"] = rows["original"]
            save(work / "measurements" / (project.module + ".json"), costs)
        paired(project, {"original": build}, roots, paths, repeat, checkpoint)
    return costs


def measurements_text(data):
    rows = data["samples"]
    lines = [f"{len(rows)} fresh processes per phase, {len(data['roots'])} public roots"]
    for engine in ["lean", "export", *data["checkers"]]:
        ns = median(r[engine]["wall_ns"] for r in rows)
        rss = median(r[engine]["peak_rss_bytes"] for r in rows)
        lines.append(f"  {engine:<12} {ns/1e6:10.3f} ms wall  {rss/(1 << 20):9.2f} MiB peak RSS")
    return "\n".join(lines)


def position(row):
    return row.get("span") or row.get("statement_location") or row.get("definition_location")


def locations(row):
    lines = row.get("owner_lines") or ([position(row)["line"]] if position(row) else [])
    return ", ".join("L" + str(n) for n in lines) or "no direct source range"


def closest(rows, edges, name):
    """Nearest located declarations along a directed path. Never infer a link by name."""
    reached, frontier = {name}, {name}
    distance = 0
    while frontier:
        distance += 1
        frontier = {dep for n in frontier for dep in edges.get(n, ()) if dep in rows} - reached
        reached.update(frontier)
        found = [dict(name=n, line=position(rows[n])["line"], distance=distance)
                 for n in sorted(frontier) if position(rows[n])]
        if found:
            return found
    return []


def provenance(rows, selected):
    """A nearby caller or dependency is evidence of use, not a replacement location."""
    forward, reverse = {}, defaultdict(list)
    for name, row in rows.items():
        forward[name] = row["local_dependencies"]
        for dep in forward[name]:
            reverse[dep].append(name)
    result = {}
    for row in selected:
        name = row["name"]
        if not position(row) and not row.get("owner_lines"):
            result[name] = {"callers": closest(rows, reverse, name), "uses": closest(rows, forward, name)}
    return result


def explanations(data, *, name=None, top=8, part="original", source=None):
    """Show attribution evidence without eliding expensive generated helpers."""
    section = data.get(part)
    if not isinstance(section, dict) or "profile" not in section:
        if "profile" not in data or part != "original":
            raise Rejected("explain", f"file does not contain a {part} profile")
        section = data
    prof = section["profile"]
    rows = prof["declarations"]
    by_name = {d["name"]: d for d in rows}
    if name and name not in by_name:
        raise Rejected("explain", f"unknown declaration {name}")
    if source:
        if sha(source) != section["source"]["sha256"]:
            raise Rejected("explain", "source digest differs from the measured source")
        raw = source.read_bytes()
    raw_lines = raw.split(b"\n") if source else []
    lines = [f"{data['module']}  {part}  {prof['count']} declarations  "
             f"{prof['closure_count']:,} reachable constants"]
    frontend = section.get("frontend")
    if frontend:
        lines.append(f"  Frontend imports {frontend['load_ns']/1e6:.3f} ms  "
                     f"commands {frontend['elaboration_ns']/1e6:.3f} ms")
    lines.append(f"  Object read {prof['read_ns']/1e6:.3f} ms  "
                 f"replay imports {prof['import_ns']/1e6:.3f} ms  "
                 f"kernel {prof['kernel_ns']/1e6:.3f} ms")
    if name:
        selected = [by_name[name]]
        selected += [d for d in rows if name in d.get("owners", [])]
    else:
        selected = sorted((d for d in rows if d["diagnostic"]),
                          key=lambda r: -r["diagnostic"]["allocations"])[:top]
    related = provenance(by_name, selected)
    for row in selected:
        diag = row["diagnostic"]
        lines.append(f"\n{row['name']}  {locations(row)}  {row['value_nodes']:,} value nodes")
        if row.get("owners"):
            lines.append("  Generated helper used by " + ", ".join(row["owners"]))
        if source and row.get("span"):
            span = row["span"]
            excerpt = raw[span["body_start"]:span["body_end"]].decode()
            lines.append("  " + excerpt[:320].replace("\n", "\n  ") + ("…" if len(excerpt) > 320 else ""))
            sites = [(t["tactic"], 1 + raw.count(b"\n", 0, t["start"]))
                     for t in span.get("tactics", []) if span["body_start"] <= t["start"] < span["body_end"]]
            if sites:
                names = ", ".join(f"{kind} L{line}" for kind, line in sites[:top])
                lines.append("  Parsed tactics  " + names + ("…" if len(sites) > top else ""))
        if source and not row.get("span") and position(row):
            line = position(row)["line"]
            if type(line) is not int or not 1 <= line <= len(raw_lines):
                raise Rejected("explain", "declaration location outside the source")
            lines.append("  " + raw_lines[line - 1].decode()[:320])
        for key, label in (("callers", "Used from"), ("uses", "Depends on")):
            for nearby in related.get(row["name"], {}).get(key, [])[:top]:
                hops = nearby["distance"]
                via = "direct" if hops == 1 else f"{hops} edges"
                lines.append(f"  {label}  {nearby['name']}  L{nearby['line']}  ({via})")
        if diag:
            lines.append(f"  Diagnostic recheck  {diag['allocations']:,} allocations  "
                         f"{diag['unfolds']:,} unfolds")
            for item in diag["reductions"][:top]:
                share = item["count"] / max(1, diag["unfolds"])
                lines.append(f"  {item['count']:>10,}  {share:>6.1%}  {item['constant']}")
        if row["local_dependencies"]:
            lines.append("  Local dependencies  " + ", ".join(row["local_dependencies"]))
        lines.append("  Axioms  " + (", ".join(row["axioms"]) or "none"))
    lines.append("\nUnfold counts measure frequency. The diagnostic rechecks are outside timed replay.")
    return "\n".join(lines)


def survey(project, work, dest, *, fresh=False):
    """Index the local import graph. Resume via independently keyed object profiles."""
    files = package_files(project)
    result = {**describe(project), "expected": sorted(files), "modules": {}, "complete": False}
    for name in [project.module, *sorted(set(files) - {project.module})]:
        try:
            # The root Lake build has already prepared every imported object.
            target = project if name == project.module else Project(
                project.path, name, project.timeout, build=False)
            if target.file != files[name]:
                raise Rejected("input", "module disagrees with the Lake trace")
            data, hit = profile(target, work, fresh=fresh)
            p = data["profile"]
            key, inputs = target.fingerprint()
            if inputs != data["inputs"]:
                raise Rejected("pin", "module changed during survey")
            record = {k: p[k] for k in ("kernel_ns", "kernel_allocations", "count", "read_ns",
                                        "import_ns", "closure_count")}
            record.update(checkpoint="profiles/" + key + ".json", reused=hit,
                          frontend_ns=data["frontend"]["elaboration_ns"], source=data["source"])
            print(f"{name}  {p['kernel_ns']/1e6:.3f} ms kernel" + ("  [checkpoint]" if hit else ""), flush=True)
        except Rejected as exc:
            # Never classify an unsupported module as successfully profiled.
            record = {"failed": exc.stage, "metrics": exc.metrics}
            print(f"{name}  rejected by {exc.stage}", flush=True)
        result["modules"][name] = record
        write_report(dest, "survey", result)
    result["complete"] = not any("failed" in r for r in result["modules"].values())
    write_report(dest, "survey", result)
    return result
