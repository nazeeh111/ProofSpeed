"""Read-only explanations and incremental profiling across Lake modules."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import re
from statistics import median
import tempfile

from .check import FOUNDATIONS, paired, public_roots, tools
from .compiler import declaration_map, describe, profile, profile_digest
from .optimize import Edit, annotate, apply
from .package import package_files
from .project import Build, Project
from .run import Rejected, digest, save, sha, write_report
from .verify import check_map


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


def _count(value, field):
    if type(value) is not int or value < 0:
        raise Rejected("explain", f"invalid {field} count")
    return value


def _section(data, part):
    if not isinstance(data, dict):
        raise Rejected("explain", "expected a profile or compiler report")
    if "checkpoint_sha256" in data:
        payload = {k: v for k, v in data.items() if k != "checkpoint_sha256"}
        if profile_digest(payload) != data["checkpoint_sha256"]:
            raise Rejected("explain", "checkpoint checksum differs, rerun profile --fresh")
    section = data.get(part)
    if not isinstance(section, dict) or "profile" not in section:
        if "profile" not in data or part != "original":
            raise Rejected("explain", f"file does not contain a {part} profile")
        section = data
    prof = section["profile"]
    rows = prof["declarations"]
    if not isinstance(rows, list) or len(rows) != _count(prof["count"], "declaration"):
        raise Rejected("explain", f"{part} declaration inventory differs from its count")
    size = section.get("source", {}).get("bytes")
    if size is not None:
        _count(size, "source byte")
    by_name = {}
    for row in rows:
        name = row["name"]
        if not isinstance(name, str) or not name or name in by_name:
            raise Rejected("explain", f"invalid or duplicate {part} declaration name")
        by_name[name] = row
        _span(row, size)
        _count(row["value_nodes"], "value node")
        diag = row["diagnostic"]
        if diag is not None:
            _count(diag["allocations"], "allocation")
            unfolds = _count(diag["unfolds"], "unfold")
            # Only the most frequent reductions may have been recorded.
            if sum(_count(item["count"], "reduction") for item in diag["reductions"]) > unfolds:
                raise Rejected("explain", f"reduction counts exceed unfolds for {name}")
    return section, by_name


_TACTIC_WORD = re.compile(rb"[A-Za-z_][A-Za-z0-9_']*")


def _span(row, size):
    """Validate byte intervals independently of the optional source file."""
    span = row.get("span")
    if span is None:
        return
    name = row["name"]
    lo, hi, line = span["body_start"], span["body_end"], span["line"]
    start, end = span.get("start", 0), span.get("end", hi)
    if (span.get("name", name) != name or any(type(x) is not int for x in (start, end, lo, hi, line))
            or not 0 <= start <= lo < hi <= end or line < 1 or (size is not None and end > size)):
        raise Rejected("explain", f"invalid source span for {name}")
    tactics = span.get("tactics", [])
    if not isinstance(tactics, list):
        raise Rejected("explain", f"expected tactic spans for {name}")
    # Lean records tactics across the command, including proofs in binder types.
    previous = span.get("start", lo)
    for site in tactics:
        if not isinstance(site, dict):
            raise Rejected("explain", f"invalid tactic entry for {name}")
        a, b, label = site.get("start"), site.get("end"), site.get("tactic")
        if (type(a) is not int or type(b) is not int or not previous <= a < b <= hi or a < lo < b
                or not isinstance(label, str) or not label):
            raise Rejected("explain", f"invalid or overlapping tactic span for {name}")
        previous = b


def _source(section, path):
    raw = path.read_bytes()
    if digest(raw) != section["source"]["sha256"]:
        raise Rejected("explain", "source digest differs from the measured source")
    if section["source"].get("bytes", len(raw)) != len(raw):
        raise Rejected("explain", "source length differs from the measured source")
    for row in section["profile"]["declarations"]:
        span = row.get("span")
        if not span:
            continue
        if span.get("end", span["body_end"]) > len(raw):
            raise Rejected("explain", f"invalid source span for {row['name']}")
        for site in span.get("tactics", []):
            start, end = site["start"], site["end"]
            if end <= span["body_start"] and b":=" not in raw[end:span["body_start"]]:
                raise Rejected("explain", f"tactic outside the recorded proof for {row['name']}")
            label = _TACTIC_WORD.match(raw, start)
            if (not label or label.end() > end or label[0].decode() != site["tactic"]
                    or raw[end-1:end].isspace() or (end < len(raw) and raw[end] & 0xc0 == 0x80)):
                raise Rejected("explain", f"tactic differs from measured source for {row['name']} at byte {start}")
    return raw


def _excerpt(row, raw, *, complete=False):
    span = row["span"]
    lo, hi, line = span["body_start"], span["body_end"], span["line"]
    if not 1 + raw.count(b"\n", 0, span.get("start", 0)) <= line <= 1 + raw.count(b"\n", 0, lo):
        raise Rejected("explain", f"invalid source span for {row['name']}")
    try:
        excerpt = raw[lo:hi].decode()
    except UnicodeDecodeError as exc:
        raise Rejected("explain", f"invalid UTF-8 proof span for {row['name']}") from exc
    return excerpt if complete or len(excerpt) <= 320 else excerpt[:320] + "…"


def _check_edits(data, before, after):
    """Reconcile edits with their source owners, even when a helper's value changed."""
    offset = previous = 0
    projected, replacements = {}, []
    edits = sorted(data["edits"], key=lambda edit: edit["start"])
    if not edits and data["contract"]["changed"]:
        raise Rejected("explain", "missing edits for changed proofs")
    for edit in edits:
        name, a, b = edit["name"], edit["start"], edit["end"]
        owner = before.get(name)
        span = owner and owner.get("span")
        if (not span or type(a) is not int or type(b) is not int or a < previous
                or not span["body_start"] <= a < b <= span["body_end"]):
            raise Rejected("explain", f"edit lies outside the recorded proof or overlaps another edit for {name}")
        if edit["rule"] == "certificate" and "tactics" in span and not any(
                (a, b) == (site["start"], site["end"]) for site in span["tactics"]):
            raise Rejected("explain", f"edit differs from the parsed tactic span for {name}")
        target = after[name].get("span")
        replacement = edit["replacement"].encode()
        end = a + offset + len(replacement)
        if not target or not target["body_start"] <= a + offset < end <= target["body_end"]:
            raise Rejected("explain", f"edit differs from the measured source span of candidate {name}")
        replacements.append((a + offset, end, replacement))
        start = projected[name][0] if name in projected else span["body_start"] + offset
        offset = end - b
        projected[name] = (start, span["body_end"] + offset)
        previous = b
    for name, expected in projected.items():
        span = after[name]["span"]
        if (span["body_start"], span["body_end"]) != expected:
            raise Rejected("explain", f"edits do not match the measured source span for {name}")
    rules = {row["name"]: row["rule"] for row in declaration_map(data)}
    for row in data["declarations"]:
        if "rule" in row and row["rule"] != rules[row["name"]]:
            raise Rejected("explain", f"edit rule differs from the recorded owner for {row['name']}")
    return replacements


def _check_owners(rows):
    # Repeat the compiler's dependency walk on private row copies, including
    # helpers that acquired or lost a caller in the candidate.
    copies = [row.copy() for row in rows.values()]
    annotate({"declarations": copies}, {"spans": [r["span"] for r in copies if r["span"]]})
    for derived in copies:
        name = derived["name"]
        if any(derived[key] != rows[name][key] for key in ("owners", "owner_lines")):
            raise Rejected("explain", f"helper attribution differs from dependencies for {name}")
        if derived.get("closure_allocations") != rows[name].get("closure_allocations"):
            raise Rejected("explain", f"inconsistent diagnostic allocation total for {name}")


def _accepted_report(data):
    """Use identical admission rules for every view of a recorded accepted report."""
    if not isinstance(data, dict) or data.get("accepted") is not True or data.get("reasons") != []:
        raise Rejected("explain", "comparison needs an accepted compiler report, use --candidate for a trial")
    original, before = _section(data, "original")
    candidate, after = _section(data, "candidate")
    a, b = original["profile"], candidate["profile"]
    if (a["lean"] != data["lean"] or a["lean"] != b["lean"]
            or not a["lean_commit"] or a["lean_commit"] != b["lean_commit"]):
        raise Rejected("explain", "compiler versions differ between profiles")
    contract = data["contract"]
    changed = contract["changed"]
    if (not isinstance(changed, list) or len(set(changed)) != len(changed)
            or _count(contract["checked"], "contract") != len(before)):
        raise Rejected("explain", "incomplete or ambiguous change record")
    check_map(data["declarations"], a, b, changed, False, data["module"])
    if set(changed) != {key for key in before if before[key]["value_hash"] != after[key]["value_hash"]}:
        raise Rejected("explain", "recorded changes differ from declaration value hashes")
    _check_owners(before)
    _check_owners(after)
    replacements = _check_edits(data, before, after)
    return {"original": (original, before), "candidate": (candidate, after)}, replacements


def compare_declarations(data, name):
    """Pair one declaration and its helper group in an accepted, recorded report."""
    if not name:
        raise Rejected("usage", "--compare requires --name")
    pair, _ = _accepted_report(data)
    before, after = pair["original"][1], pair["candidate"][1]
    changed = data["contract"]["changed"]
    if name not in before:
        raise Rejected("explain", f"unknown declaration {name}")
    helpers = sorted(key for key in before if name in before[key]["owners"] or name in after[key]["owners"])
    return [{"name": key, "changed": key in changed, "original": before[key], "candidate": after[key]}
            for key in (name, *helpers)]


def _check_source_pair(data, *, original=None, candidate=None):
    """Check every supplied side against the measured edit result, without reopening files."""
    notice = 0
    target = data["candidate"]["source"]["sha256"]
    if data.get("verification_only"):
        evidence = data["performance_evidence"]
        notice = _count(evidence["release_notice_bytes"], "release notice byte")
        target = evidence["measured_source"]
    if original is not None:
        edited = apply(original, [Edit(**edit) for edit in data["edits"]])
        if digest(edited) != target:
            raise Rejected("explain", "recorded edits differ from the measured source digest")
        size = data["candidate"]["source"].get("bytes")
        if size is not None and len(edited) + notice != size:
            raise Rejected("explain", "recorded edits do not reproduce the candidate length")
    if candidate is not None:
        length = len(candidate) - notice
        if length < 0 or digest(candidate[:length]) != target:
            raise Rejected("explain", "recorded edits do not reproduce the candidate")
        if original is not None and candidate[:length] != edited:
            raise Rejected("explain", "recorded edits do not reproduce the candidate")
        return length, notice


def comparison_text(data, *, name, source=None, candidate_source=None):
    if (source is None) != (candidate_source is None):
        raise Rejected("usage", "provide both --source and --candidate-source or neither")
    pairs = compare_declarations(data, name)
    lines = [f"{data['module']}  Recorded comparison  original → candidate"]
    if data.get("verification_only"):
        lines.append("Packaged verification profile. Timing evidence is separate.")
    sources = {}
    if source is not None:
        sources = {"original": _source(data["original"], source),
                   "candidate": _source(data["candidate"], candidate_source)}
        length, notice = _check_source_pair(data, **sources)
        lines.append(f"Reapplied edits match {length:,} bytes" +
                     (f" before the {notice:,}-byte release notice." if notice else "."))
    for pair in pairs:
        a, b = pair["original"], pair["candidate"]
        label = "value hash changed" if pair["changed"] else "value hash unchanged"
        lines.append(f"\n{pair['name']}  {locations(a)} → {locations(b)}  {label}")
        if pair["name"] != name:
            sides = [side for side in ("original", "candidate") if name in pair[side]["owners"]]
            lines.append("  Generated helper used in " + " and ".join(sides))
        elif a["owners"] or b["owners"]:
            for side in ("original", "candidate"):
                owners = ", ".join(pair[side]["owners"]) or "none"
                lines.append(f"  {side.capitalize()} source owners  {owners}")
        lines.append(f"  Value nodes  {a['value_nodes']:,} → {b['value_nodes']:,}")
        for key in ("allocations", "unfolds"):
            values = ["unmeasured" if row["diagnostic"] is None else f"{row['diagnostic'][key]:,}"
                      for row in (a, b)]
            lines.append(f"  Diagnostic {key}  " + " → ".join(values))
        axioms = [", ".join(row["axioms"]) or "none" for row in (a, b)]
        lines.append("  Recorded axioms  " + (axioms[0] if axioms[0] == axioms[1] else " → ".join(axioms)))
        for side, raw in sources.items():
            if pair[side]["span"]:
                text = _excerpt(pair[side], raw, complete=True).replace("\n", "\n    ")
                lines.append(f"  {side.capitalize()} proof\n    {text}")
    lines.append("\nDiagnostic counts are outside timed replay. No rebuild or proof check was run.")
    return "\n".join(lines)


def explanations(data, *, name=None, top=8, part="original", source=None):
    """Show attribution evidence without eliding expensive generated helpers."""
    accepted = data.get("accepted", False) if isinstance(data, dict) else False
    if type(accepted) is not bool:
        raise Rejected("explain", "expected a boolean acceptance decision")
    if accepted:
        pair, replacements = _accepted_report(data)
        section, by_name = pair[part]
    else:
        section, by_name = _section(data, part)
    raw = _source(section, source) if source else None
    if accepted and raw is not None:
        _check_source_pair(data, **{part: raw})
        if part == "candidate" and any(raw[a:b] != replacement for a, b, replacement in replacements):
            raise Rejected("explain", "recorded edit differs from the candidate proof bytes")
    prof = section["profile"]
    rows = prof["declarations"]
    if name and name not in by_name:
        raise Rejected("explain", f"unknown declaration {name}")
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
            lines.append("  " + _excerpt(row, raw, complete=bool(name)).replace("\n", "\n  "))
            for label, body in (("Header tactics", False), ("Parsed tactics", True)):
                sites = [(t["tactic"], 1 + raw.count(b"\n", 0, t["start"]))
                         for t in span.get("tactics", []) if (t["start"] >= span["body_start"]) == body]
                if sites:
                    names = ", ".join(f"{kind} L{line}" for kind, line in sites[:top])
                    lines.append(f"  {label}  " + names + ("…" if len(sites) > top else ""))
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
