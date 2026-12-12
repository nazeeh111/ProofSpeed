"""Replay the release libraries from trusted upstream files and build an external consumer."""
from __future__ import annotations

import argparse
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.cases import CASES, HERE, ROOT, prepare
from bench.compare import ENGINES
from bench.evidence import distribution
from bench.geometry.standalone import check_roots
from proofspeed_cli.check import nanoda_config, nanoda_receipt, validate_log, verify_export
from proofspeed_cli.package import rollback
from proofspeed_cli.run import digest, read, save, sha


def require(value, message):
    if not value:
        raise ValueError(message)


def run(cwd, *argv):
    return subprocess.check_output(argv, text=True, cwd=cwd, stderr=subprocess.STDOUT,
                                   env={k: v for k, v in os.environ.items()
                                        if k not in {"LEAN_PATH", "LEAN_SRC_PATH", "LEAN_OPTS", "LEAN_SYSROOT"}})


def entries(case):
    return read(ROOT / "checked" / case.capitalize() / "proofspeed/declarations.json")


def print_axioms(names):
    return "".join(f"#print axioms {name}\n" for name in sorted(names))


def verify_one(case, work, checkout, assets=None):
    original, _ = prepare(case, work / case, checkout if case == "raft" else None)
    module = CASES[case]["module"]
    library = ROOT / "checked" / case.capitalize()
    package = library / "proofspeed"
    state, report = read(package / "state.json"), distribution(case, library)
    evidence = ROOT / "results/recheck" / f"proofspeed-{case}.json"
    print(f"Verifying {module} against pinned source", flush=True)
    receipt = work / (case + "-receipt.json")
    closure = work / (case + ".ndjson.gz")
    result = run(ROOT, ROOT / "bin/proofspeed", "verify", original, module, library,
                 "--work", work / "verify", "--json", receipt, "--export", closure,
                 "--check", HERE / "consumers" / (case + ".lean"),
                 *(x for engine in ENGINES for x in ["--engine", engine]))
    print(result, end="", flush=True)
    data = read(receipt)
    expected = read(evidence)["data"]
    changed = sorted(data["contract"][module]["changed"])
    require(changed and changed == sorted(expected["decision"]["changed"]), "proof bodies differ")
    require(data["emitted"] == state["emitted"] and not data["restored"], "file is not the release edition")
    roots = data["checks"]["export"]["roots"]
    require(roots and set(roots) == set(data["axioms"]), "root list mismatch")
    for name in ["original", "candidate"]:
        object_sha = report["verification"][name][0]["export"]["sha256"]
        require(all(s["export"]["sha256"] == object_sha for s in expected["blocks"][name]["measurements"]),
                "Linux and release export differ")
    raw = work / (case + ".ndjson")
    with gzip.open(assets / closure.name if assets else closure, "rb") as f, raw.open("xb") as output:
        shutil.copyfileobj(f, output)
    meta = verify_export(raw, roots, data["lean"])
    require(meta["sha256"] == data["checks"]["export"]["sha256"] ==
            report["verification"]["candidate"][0]["export"]["sha256"],
            "downloaded closure differs from the rebuilt export")
    config = work / (case + "-nanoda.json")
    save(config, nanoda_config(raw))
    nanoda = nanoda_receipt(run(work, "nanoda_bin", config), meta)
    validate_log("leanchecker", run(work, "leanchecker", "--from-export", raw))
    # Roll back a disposable copy, and ensure the new build is actually usable.
    copy = work / (case + "-rollback")
    shutil.copytree(library, copy, ignore=shutil.ignore_patterns(".lake", ".proofspeed"))
    require(rollback(copy) and not rollback(copy), "rollback was not idempotent")
    require(sha(copy / state["file"]) == state["original"], "rollback did not restore upstream bytes")
    run(copy, "lake", "build")
    run(copy, "lake", "env", "lean", "proofspeed/Check.lean")
    restored = copy / "Restored.lean"
    restored.write_text(f"import {module}\n" + print_axioms(changed))
    text = run(copy, "lake", "env", "lean", "-j1", restored.name)
    before = [{"name": row["name"], "axioms_after": row["axioms_before"]} for row in entries(case)]
    require(check_roots(text, restored, before) == changed, "incomplete restored axiom check")
    return {"checked": data["contract"][module]["checked"], "changed": changed, "roots": len(roots),
            "axioms": sorted(set(a for axioms in data["axioms"].values() for a in axioms)),
            "source_sha256": data["emitted"], "export_sha256": meta["sha256"],
            "nanoda": nanoda, "lean4lean": data["checks"]["lean4lean"]["declarations"],
            "leanchecker": True, "rollback_rebuilt": True, "rollback_axioms_checked": changed}


def external(work):
    app = work / "consumer"
    app.mkdir()
    shutil.copyfile(ROOT / "lean-toolchain", app / "lean-toolchain")
    lines = ['name = "anIndependentClient"', 'defaultTargets = ["Client"]']
    for name, path in [("triangles", ROOT / "checked/Counts"), ("FVSquad", ROOT / "checked/Raft"),
                       ("proofspeed", ROOT)]:
        lines += ["", "[[require]]", f'name = "{name}"', f'path = {json.dumps(str(path))}']
    lines += ["", "[[lean_lib]]", 'name = "Client"']
    (app / "lakefile.toml").write_text("\n".join(lines) + "\n")
    rows = entries("counts") + entries("raft")
    changed = {r["name"] for r in rows if r["changed"]}
    anchors = {"FVSquad.IsContinuousEnts.ICE4_gap_false", "FVSquad.IsContinuousEnts.ICE5_overlap_false"}
    src = """import Bench.Counts
import FVSquad.IsContinuousEnts
import ProofSpeed.Command

example : Counts.pairs 768 = 294528 := Counts.handshakes
open FVSquad.IsContinuousEnts
example (es : List Nat) : isContinuousEnts [] es = true := ICE1_empty_msg_true es
example : isContinuousEnts [5] [9] = false := ICE4_gap_false 5 9 (by decide)
example : isContinuousEnts [5] [4] = false := ICE5_overlap_false 5 4 (by decide)
#proofspeed FVSquad.IsContinuousEnts.ICE4_gap_false
""" + print_axioms(changed | anchors)
    (app / "Client.lean").write_text(src)
    run(app, "lake", "resolve-deps")
    run(app, "lake", "build")
    text = run(app, "lake", "env", "lean", "-j1", "Client.lean")
    checked = check_roots(text, app / "Client.lean", rows)
    require(checked == sorted(changed | anchors), "missing downstream axiom checks")
    require("does not depend on any axioms" in text and "depends on axioms" in text and
            "diagnostic" in text and not any(x in text for x in ["sorryAx", "trustCompiler", "nativeDecide"]),
            "expected downstream axiom statements and diagnostic")
    ax = [line for line in text.splitlines() if "axioms" in line and "{" not in line]
    print("\n".join(ax), flush=True)
    return {"built": True, "source_sha256": digest(src.encode()), "axioms_checked": checked, "axiom_log": ax}


def recheck(work, checkout=None, assets=None):
    work.mkdir(parents=True, exist_ok=False)
    result = {}
    for case in ["counts", "raft"]:
        result[case] = verify_one(case, work, checkout, assets)
        save(work / "recheck.json", result)
    result["client"] = external(work)
    save(work / "recheck.json", result)
    if assets:
        require(result == read(assets / "release.json")["replay"],
                "fresh export, downstream or rollback result differs from the release")
    print("ProofSpeed clean recheck passed", flush=True)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        print("::notice title=ProofSpeed clean recheck::" + json.dumps(result, separators=(",", ":")))
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--work", type=Path, required=True, help="new directory for fresh output")
    cli.add_argument("--raft", type=Path, help="existing clean checkout at the pinned revision")
    cli.add_argument("--assets", type=Path, help="also check gzip files downloaded from a release")
    args = cli.parse_args()
    try:
        recheck(args.work.resolve(), args.raft, args.assets.resolve() if args.assets else None)
    except subprocess.CalledProcessError as exc:
        text = (exc.output or "")[-1800:]
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print("::error title=Consumer or replay::" + text.replace("%", "%25").replace("\n", "%0A"))
        else:
            print(text, file=sys.stderr)
        raise
