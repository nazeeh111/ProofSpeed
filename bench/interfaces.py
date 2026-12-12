"""Compare every local module of two separately built GRH source trees.

The stock graph replay checks each actual environment. This extra comparison
covers interface drift and locates every different proof body. A changed
module is also checked against the reference parents. An unchanged body can
only inherit a subset of its old axioms from already validated dependencies.
"""
from __future__ import annotations

from copy import deepcopy
import os
from pathlib import Path
import subprocess
import tempfile

from bench.collect import digest
from bench.evidence import need
from bench.geometry.rebuild import recipe
from bench.graph import verify_build
from bench.receipts import notice
from bench.whole import STATEMENTS, TARGET, plan
from proofspeed_cli.project import Project, module_path, path_entry
from proofspeed_cli.run import read, save, sha


def validate(record, original, candidate):
    verify_build(original)
    verify_build(candidate)
    ed = candidate["edition"]
    need(original["edition"] == ed == record["edition"] and original["recipe"] == "original"
         and candidate["recipe"] == record["recipe"] and candidate["recipe"] not in ("original", "base")
         and original["complete"] and candidate["complete"], "expected complete, paired projects")
    for key, state in [("reference", original), ("build", candidate)]:
        need(record[key + "_run"] == state["source_run"] and
             record[key + "_state_sha256"] == state["state_sha256"], "unrelated objects")
    need(original["contract"] == candidate["contract"] and
         original["main"]["source_sha256"] == candidate["main"]["source_sha256"],
         "different statements or downstream consumers")
    for name in STATEMENTS:
        need(set(candidate["main"]["axioms"][name]) <= set(original["main"]["axioms"][name]),
             "root gains a transitive axiom")
    files, base, _ = plan(ed)
    proof = record["interfaces"]
    names = sorted(files)
    counts = proof["counts"]
    need(proof["ordered_modules_sha256"] == digest(names) and len(counts) == len(names) and
         all(type(n) is int and n >= 0 for n in counts) and sum(counts) == proof["checked"],
         "wrong declaration coverage")
    edits = proof["changes"]
    need(edits.keys() <= files.keys() and not edits.keys() & set(base), "unrelated change")
    measured = recipe(candidate["recipe"])[1]["data"]["decision"]["contract"]
    need(sorted(edits[TARGET[ed]]["changed"]) == sorted(measured["changed"]) and
         edits[TARGET[ed]]["checked"] == measured["checked"], "contract differs from the selected trial")
    for name, check in edits.items():
        need(counts[names.index(name)] == check["checked"] and check["changed"] and
             check["replayed"] is True, "unverified changed proof")
    need("Main" not in edits and "Statements" not in edits, "changed end results")


def emit(record):
    data = deepcopy(record)
    counts = data["interfaces"].pop("counts")
    notice("interfaces", {"digest": digest(record), "record": data})
    for i in range(0, len(counts), 400):
        notice(f"counts.{i // 400}", counts[i:i+400])


def restore(messages):
    data = deepcopy(messages["interfaces"]["record"])
    size = len(plan(data["edition"])[0])
    data["interfaces"]["counts"] = [n for i in range((size+399) // 400) for n in messages[f"counts.{i}"]]
    need(digest(data) == messages["interfaces"]["digest"], "different interface receipt")
    return data


def compare(p, old, new, order):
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
    return {"checked": sum(v["checked"] for v in rows.values()), "changes": changes,
            "ordered_modules_sha256": digest(sorted(rows)), "counts": [rows[n]["checked"] for n in sorted(rows)]}


def run(project, out, state, state_sha, reference):
    before = read(reference / "state.json")
    before["state_sha256"] = sha(reference / "state.json")
    after = {**state, "state_sha256": state_sha}
    verify_build(before)
    verify_build(after)
    need(before["edition"] == project.name and before["complete"] and before["recipe"] == "original",
         "wrong original build")
    cache = reference / "objects.tar.zst"
    need(sha(cache) == before["objects_sha256"], "incorrect original build digest")
    with tempfile.TemporaryDirectory(dir=out, ignore_cleanup_errors=True) as tmp:
        subprocess.run(["tar", "--zstd", "-xf", cache, ".lake/build/lib/lean"], cwd=tmp, check=True)
        p = Project(project, "Main", 2400, build=False)
        old, new = (base / ".lake/build/lib/lean" for base in [Path(tmp), project])
        files, base, deps = plan(project.name)
        for name in files:
            path = module_path(name).with_suffix(".olean")
            for directory in [old, new]:
                need((directory / path).is_file() and (directory / path).resolve() == directory / path,
                     f"missing or indirect object {name}")
        proof = compare(p, old, new, base + deps)
    record = {"interfaces": proof, "recipe": state["recipe"], "edition": project.name,
              "source_run": os.environ.get("GITHUB_RUN_ID"), "commit": os.environ.get("GITHUB_SHA"),
              "reference_run": before["source_run"], "reference_state_sha256": before["state_sha256"],
              "build_run": after["source_run"], "build_state_sha256": state_sha}
    validate(record, before, after)
    save(out / "interfaces.json", record)
    emit(record)
