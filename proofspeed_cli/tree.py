"""Compare actual Lean objects across a pair of complete local import graphs."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import tempfile

from .check import FOUNDATIONS, independent, lean4lean_count, public_roots, required_checkers, tools
from .inspect import replay_tree
from .project import Build, Project, module_path, path_entry
from .run import Rejected, digest, read, sha
from .verify import write_export

STABLE = ("name", "kind", "universes", "type_hash", "kernel_replayed", "private", "internal")


def need(condition, message):
    if not condition:
        raise Rejected("verify-tree", message)


def names_digest(names):
    return digest((json.dumps(names, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode())


def combine(left, right, changes):
    """Use actual structural comparison results for the change bits.

    Lean hashes are convenience labels. They never establish equality.
    Repeated names in different modules have separate records.
    """
    need(left.keys() == right.keys() and changes.keys() <= right.keys(), "incomplete declaration tables")
    result = {}
    for module in sorted(left):
        a, b = ({r["name"]: r for r in obj[module]} for obj in (left, right))
        need(len(a) == len(left[module]) and len(b) == len(right[module]) and a.keys() == b.keys(),
             f"unmatched declarations in {module}")
        changed = set(changes.get(module, {}).get("changed", []))
        need(changed <= b.keys(), "unknown changed declaration")
        records = []
        for name in sorted(b):
            old, new = a[name], b[name]
            need(all(old[k] == new[k] for k in STABLE), f"identity changed in {module}.{name}")
            if new["kernel_replayed"]:
                need(set(new["axioms"]) <= set(old["axioms"]) <= set(FOUNDATIONS),
                     f"additional axiom for {module}.{name}")
            else:
                need(old["axioms"] is None and new["axioms"] is None, "runtime value has axioms")
            if name in changed:
                need(new["kind"] == "theorem" and new["kernel_replayed"], "unexpected body change")
            else:
                need(old["value_hash"] == new["value_hash"], f"unreported body change in {module}.{name}")
            records.append({**new, "changed": name in changed, "original_axioms": old["axioms"],
                            "original_value_hash": old["value_hash"], "original_value_nodes": old["value_nodes"]})
        result[module] = records
    return result


def counts(rows):
    entries = [r for batch in rows.values() for r in batch]
    proofs = [r for r in entries if r["kind"] == "theorem"]
    return {"modules": len(rows), "declarations": len(entries), "theorems": len(proofs),
            "changed": sum(r["changed"] for r in entries),
            "replayed": sum(r["kernel_replayed"] for r in entries),
            "axioms_removed": sum(r["axioms"] != r["original_axioms"] for r in entries),
            "original_theorem_nodes": sum(r["original_value_nodes"] for r in proofs),
            "theorem_nodes": sum(r["value_nodes"] for r in proofs),
            "original_value_nodes": sum(r["original_value_nodes"] for r in entries),
            "value_nodes": sum(r["value_nodes"] for r in entries)}


def compare_objects(p, old, new, order):
    rows = {}
    for start in range(0, len(order), 48):
        names = order[start:start + 48]
        batch, _ = p.json("interfaces", [p.probe, "inventory", old, new, *names])
        need(set(batch) == set(names) and not rows.keys() & batch.keys(), "incomplete interface batch")
        rows.update(batch)
    # Deliberately use the original import objects on both sides for each
    # differing proof. The candidate may not borrow a larger axiom allowance.
    env = dict(p.env)
    imports = [d for d in env["LEAN_PATH"].split(os.pathsep) if Path(d).resolve() != new]
    env["LEAN_PATH"] = os.pathsep.join([path_entry(old), *imports])
    changes = {}
    for name in order:
        if not rows[name]["changed"]:
            continue
        rel = module_path(name).with_suffix(".olean")
        result, _ = p.json("contract", [p.probe, "compare", old / rel, new / rel], env=env)
        need(result == rows[name], "different proof changes on replay")
        changes[name] = {**result, "replayed": True}
    return rows, changes


def local_receipt(text, modules, expected):
    count = lean4lean_count(text, {"replay_commands": expected})
    seen = re.findall(r"^replaying ([\w.]+)\s*$", text, re.M)
    need(sorted(seen) == sorted(modules), "Lean4Lean checked a different module set")
    need(len(re.findall("^adding ", text, re.M)) == count, "incomplete addition log")
    return {"declarations": count, "modules": len(seen), "modules_sha256": names_digest(sorted(seen))}


def checker_groups(modules):
    """Partition into disjoint prefixes accepted by the stock Lean4Lean CLI."""
    groups = {}
    for row in modules:
        name = row["module"]
        need(name not in groups, "duplicate module in Lean4Lean scope")
        groups[name] = []
    for row in modules:
        parts = row["module"].split(".")
        first = next(".".join(parts[:end]) for end in range(1, len(parts)+1)
                     if ".".join(parts[:end]) in groups)
        groups[first].append(row)
    return {k: group for k, group in groups.items() if group}


def separate_replay(project, binary, modules):
    # Keep independently addressable modules in separate processes. A
    # nonzero status is a rejection, even if the checker printed success.
    receipts = []
    for prefix, group in checker_groups(modules).items():
        text, process = project.run("lean4lean", [binary, "--verbose", prefix])
        count = sum(row["replay_commands"] for row in group)
        scope = local_receipt(text, [r["module"] for r in group], count)
        receipts.append({"prefix": prefix, **process, **scope})
    return {"accepted": True, "processes": receipts, "modules": sum(r["modules"] for r in receipts),
            "declarations": sum(r["declarations"] for r in receipts),
            "total_wall_ns": sum(r["wall_ns"] for r in receipts),
            "max_peak_rss_bytes": max(r["peak_rss_bytes"] for r in receipts)}


def verify_tree(project, package, work, engines, consumer=None, export=None, expected_map=None):
    """The caller supplies a trusted original. Never infer equality from a digest."""
    emitted = Project(package.resolve(), project.module, project.timeout)
    need(emitted.version == project.version, "different Lean versions")
    need(read(project.path / "lake-manifest.json")["packages"] ==
         read(emitted.path / "lake-manifest.json")["packages"], "different dependency pins")
    engines = required_checkers(engines)
    paths = tools(emitted, engines)
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work, ignore_cleanup_errors=True) as tmp:
        inputs, builds, clients = {}, {}, {}
        for role, p in [("original", project), ("candidate", emitted)]:
            folder = Path(tmp) / role
            folder.mkdir()
            obj = Build(folder, p.file, p.cached_olean, p.env, {})
            p.require_resolution(p.module, obj.olean, obj.env, folder)
            inputs[role] = replay_tree(p, declarations=True)
            builds[role] = obj
            clients[role] = p.downstream(obj, consumer)
        need(clients["original"]["sha256"] == clients["candidate"]["sha256"], "different consumers")
        original, trial = (v["tree"] for v in inputs.values())
        left, right = (v.pop("declarations") for v in [original, trial])
        need(left.keys() == right.keys(), "different local import closure")
        order = [row["module"] for row in original["modules"]]
        before, after = (p.path / ".lake/build/lib/lean" for p in (project, emitted))
        compared, changes = compare_objects(emitted, before, after, order)
        need(all(compared[n]["checked"] == len(right[n]) for n in order), "different object counts")
        declarations = combine(left, right, changes)
        if expected_map is not None:
            expected = read(expected_map)
            if isinstance(expected, dict) and expected.get("proofspeed_report") == "verify-tree":
                expected = expected["declarations"]
            need(expected == declarations, "declaration map differs from the checked projects")
        roots = public_roots({"declarations": right[project.module]})
        need(roots, "no public theorem roots in the named module")
        candidate = builds["candidate"]
        checks = independent(emitted, candidate, roots, {k: v for k, v in paths.items() if k != "lean4lean"})
        root_axioms = {r["name"]: r["axioms"] for r in right[project.module] if r["name"] in roots}
        need(set(checks["export"]["axioms"]) == {a for group in root_axioms.values() for a in group},
             "exported axiom list differs from the stock graph")
        if "lean4lean" in paths:
            checks["lean4lean"] = separate_replay(emitted, paths["lean4lean"], trial["modules"])
        if export is not None:
            write_export(candidate.home / "closure.ndjson", export)
    return {"module": project.module, "lean": project.version,
            "counts": counts(declarations), "declarations": declarations, "changes": changes,
            "map_checked": expected_map is not None, "graphs": inputs, "consumers": clients,
            "checks": checks, "checkers": {k: sha(v) for k, v in paths.items()},
            "axioms": root_axioms}
