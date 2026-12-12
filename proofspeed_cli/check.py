"""Stock Lean export and independent checker adapters."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
from statistics import median

from .project import PINS, Project, Build
from .run import Rejected, save, sha

FOUNDATIONS = ["Classical.choice", "Quot.sound", "propext"]


def validate_log(engine: str, text: str) -> int:
    # Require an explicit success receipt in addition to a zero process status.
    if re.search(r"found a problem|incompatible header|panicked|uncaught exception|"
                 r"failed to|^error:|pretty printer errors?|skipp(?:ed|ing) exported", text, re.I | re.M):
        raise Rejected(engine, text[-1000:])
    patterns = {
        "lean4lean": r"^checked ([1-9]\d*) declarations\s*$",
        "nanoda": r"^Checked ([1-9]\d*) declarations with no errors\s*$",
        "leanchecker": r"^Lean default kernel accepts the solution\s*$",
    }
    hits = list(re.finditer(patterns[engine], text, re.M | re.I))
    if len(hits) != 1 or (engine in {"nanoda", "lean4lean"} and
                          len(re.findall(r"^checked\b", text, re.M | re.I)) != 1):
        raise Rejected(engine, f"no positive checker receipt in {text[-600:]!r}")
    hit = hits[0]
    return int(hit[1]) if hit.groups() else 1


def public_roots(profile: dict) -> list[str]:
    return sorted(d["name"] for d in profile["declarations"]
                  if d["kind"] == "theorem" and not d["private"] and not d["internal"])


def verify_export(path: Path, roots: list[str], version: str):
    """Check that publication roots are present, without retaining expression records."""
    try:
        return _export_metadata(path, roots, version)
    except (ValueError, OSError, KeyError, AttributeError, TypeError, IndexError) as exc:
        raise Rejected("export", "malformed or unreadable Lean export") from exc


def _export_metadata(path, roots, version):
    names = {0: ""}
    found = set()
    axioms = set()
    count = total = 0
    wanted = set(roots)
    with path.open("rb") as stream:
        meta = json.loads(next(stream, b"{}")).get("meta", {})
        if (meta.get("lean", {}).get("version") != version
                or meta["lean"].get("githash") != PINS[version]
                or meta.get("format", {}).get("version") != "3.1.0"):
            raise Rejected("export", "unexpected export metadata")
        for line in stream:
            # Expression, universe and projection records dominate large exports.
            if b'"in":' not in line and not line.startswith(
                    (b'{"def":', b'{"axiom":', b'{"thm":', b'{"opaque":', b'{"inductive":', b'{"quot":')):
                continue
            item = json.loads(line)
            if "inductive" in item:
                total += sum(len(item["inductive"][k]) for k in ("types", "ctors", "recs"))
            elif any(k in item for k in ("def", "axiom", "thm", "opaque", "quot")):
                total += 1
            if "in" in item:
                key = "str" if "str" in item else "num"
                part = item[key]
                prefix = names[part["pre"]]
                name = str(part["i" if key == "num" else "str"])
                names[item["in"]] = prefix + "." + name if prefix else name
            if "axiom" in item:
                name = names[item["axiom"]["name"]]
                if name not in FOUNDATIONS or item["axiom"].get("isUnsafe"):
                    raise Rejected("export", f"unsupported exported axiom {name}")
                axioms.add(name)
            if "thm" in item:
                name = names[item["thm"]["name"]]
                if name in wanted:
                    found.add(name)
                count += 1
    missing = set(roots) - found
    if missing:
        raise Rejected("export", f"missing theorem roots {sorted(missing)[:5]}")
    return {"format": meta["format"]["version"], "bytes": path.stat().st_size,
            "sha256": sha(path), "theorem_count": count, "declaration_count": total,
            "axioms": sorted(axioms), "roots": roots}


def required_checkers(requested):
    """Every distributed export must go through a checker that reads those bytes."""
    if not {"nanoda", "lean4lean"}.intersection(requested):
        raise Rejected("checker", "an independent implementation is required")
    return list(requested) if {"nanoda", "leanchecker"}.intersection(requested) else [*requested, "leanchecker"]


def tools(project: Project, requested: list[str]):
    paths = {}
    for name in requested:
        binary = {"lean4lean": "lean4lean", "nanoda": "nanoda_bin",
                  "leanchecker": "leanchecker"}[name]
        custom = os.environ.get("PROOFSPEED_" + name.upper())
        path = Path(custom).resolve() if custom else project.bin / binary
        if not path.is_file() or not os.access(path, os.X_OK):
            raise Rejected("setup", f"missing checker {name}")
        paths[name] = path
    return paths


def nanoda_config(export):
    # Nanoda prints admitted axioms by default. Bind an explicit destination
    # so this list can be matched to the ones present in the Lean export.
    return {"export_file_path": str(export), "permitted_axioms": FOUNDATIONS,
            "unpermitted_axiom_hard_error": True, "nat_extension": True,
            "string_extension": True, "print_success_message": True, "num_threads": 1,
            "print_axioms": True, "pp_to_stdout": True}


def nanoda_receipt(text, metadata):
    count = validate_log("nanoda", text)
    axioms = sorted(re.findall(r"^axiom ([^\s]+?)(?=\.\{|\s|$)", text, re.M))
    if metadata and (count != metadata["declaration_count"] or axioms != metadata["axioms"]):
        raise Rejected("nanoda", "checked count or axiom list differs from the export")
    return {"declarations": count, "axioms": axioms, "pretty_printer_errors": 0}


def lean4lean_count(text, kernel):
    actual = validate_log("lean4lean", text)
    expected = kernel.get("replay_commands")
    if not expected or actual != expected:
        raise Rejected("lean4lean", f"expected {expected} kernel declarations, checked {actual}")
    return actual


def independent(project: Project, build: Build, roots: list[str],
                paths: dict, *, validate=True, kernel=None) -> dict:
    if not roots:
        raise Rejected("export", "no public theorem roots")
    receipt = {}
    export = build.home / "closure.ndjson"
    _, cost = project.run("export", [project.bin / "leanexport", project.module, "--", *roots],
                          env=build.env, output=export)
    receipt["export"] = cost
    if validate:
        receipt["export"].update(verify_export(export, roots, project.version))
    else:
        receipt["export"].update({"bytes": export.stat().st_size, "sha256": sha(export)})
    config = build.home / "nanoda.json"
    save(config, nanoda_config(export))
    for name, path in paths.items():
        args = {"lean4lean": [path, project.module], "leanchecker": [path, "--from-export", export],
                "nanoda": [path, config]}[name]
        text, cost = project.run(name, args, env=build.env)
        result = (lean4lean_count(text, kernel or {}) if name == "lean4lean"
                  else validate_log(name, text))
        if name != "leanchecker":
            cost["declarations"] = result
            if result < len(roots):
                raise Rejected(name, "checker reports fewer declarations than the required roots")
        cost["accepted"] = True
        if name == "nanoda":
            cost.update(nanoda_receipt(text, receipt["export"] if validate else None))
        receipt[name] = cost
    return receipt


def sample(project, build, roots, paths, *, validate):
    kernel, cost = project.json("replay", [project.probe, "replay", build.olean], env=build.env)
    return {"lean": {**cost, **kernel}, **independent(project, build, roots, paths, validate=validate, kernel=kernel)}


def paired(project, builds, roots, paths, repeats, save_sample=None):
    """Alternate the order. Each kernel measurement is in a fresh process."""
    data = {name: [] for name in builds}
    for i in range(repeats):
        order = list(builds)
        if i % 2:
            order.reverse()
        for name in order:
            result = sample(project, builds[name], roots, paths, validate=(i == 0))
            if i:
                first = data[name][0]
                if result["export"]["sha256"] != first["export"]["sha256"]:
                    raise Rejected("export", "closure changed between runs")
                for engine in paths:
                    for field in ["declarations", "axioms"]:
                        if first[engine].get(field) != result[engine].get(field):
                            raise Rejected(engine, f"inconsistent checker {field} across runs")
            result["round"] = i + 1
            result["position"] = order.index(name) + 1
            data[name].append(result)
            if save_sample:
                save_sample(data)
    return data


def check_changed_export(samples):
    """Reject claims of a changed proof when both closure exports are identical."""
    before = samples["original"][0]["export"]["sha256"]
    after = samples["candidate"][0]["export"]["sha256"]
    if before == after:
        raise Rejected("export", "candidate and original closure exports are identical")


def median_regression(before, after):
    """Reject insufficient kernel gains and material time or RSS regressions.

    Each guard uses a declared relative and absolute floor for scheduler noise.
    Never use a source-length reduction as a proxy for a checking improvement.
    """
    if not before or len(before) != len(after):
        return ["unpaired samples"]
    keys = set(before[0]) - {"round", "position"}
    if "lean" not in keys or any(set(row) - {"round", "position"} != keys for row in before + after):
        return ["missing measurement"]
    for row in before + after:
        for name in keys:
            metrics = ["wall_ns", "peak_rss_bytes"]
            if name == "lean":
                metrics.extend(["kernel_ns", "kernel_allocations"])
            phase = row[name]
            if not isinstance(phase, dict) or any(type(phase.get(k)) is not int or phase[k] < 0
                                                  for k in metrics):
                return ["invalid measurement"]
            if phase.get("exit_code", 0) or phase.get("accepted", True) is not True:
                return ["failed measurement"]
    reasons = []
    for name in before[0]:
        if name in {"round", "position"}:
            continue
        if any(name not in r for r in before + after):
            return ["missing measurement"]
        def pair(key):
            return tuple(median(row[name][key] for row in rows) for rows in [before, after])
        if name == "lean":
            orig, cand = pair("kernel_ns")
            if orig <= 0 or cand >= orig * 0.95:
                reasons.append("kernel replay failed the 5% gain threshold")
            a, b = pair("kernel_allocations")
            if b >= a:
                reasons.append("kernel allocations did not decrease")
        a, b = pair("wall_ns")
        if b > a + max(5_000_000, 0.10 * a):
            reasons.append(f"{name} wall time regressed")
        a, b = pair("peak_rss_bytes")
        if b > a + max(1 << 20, 0.05 * a):
            reasons.append(f"{name} peak RSS regressed")
    return reasons


def regression(before, after):
    """Keep the median test and also reject consistent paired regressions.

    Three or more fresh pairs must be available. A 1% margin and the
    absolute floors exclude tiny changes such as a handful of RSS pages.
    Preserve the exact historical rule above to audit old observations.
    """
    reasons = median_regression(before, after)
    if reasons or len(before) < 3:
        return reasons
    for phase in before[0]:
        if phase in {"round", "position"}:
            continue
        for metric, floor, label in (("wall_ns", 5_000_000, "wall time"),
                                     ("peak_rss_bytes", 1 << 20, "peak RSS")):
            readings = ((x[phase][metric], y[phase][metric]) for x, y in zip(before, after))
            if all((b - a) > floor and (b - a) * 100 > a for a, b in readings):
                reasons.append(f"{phase} {label} regressed in every pair")
    return reasons
