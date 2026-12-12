"""Check the same Lean sources on both supported toolchains without retiming the optimizer."""
from __future__ import annotations

import argparse
import gzip
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.cases import CASES, HERE, ROOT, prepare
from bench.collect import api, fetch
from bench.evidence import need
from bench.receipts import notice
from proofspeed_cli.check import FOUNDATIONS
from proofspeed_cli.package import rollback
from proofspeed_cli.project import PINS, module_path
from proofspeed_cli.run import digest, read, save, sha


def copy_project(src, dest, version):
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns(".lake", ".proofspeed"))
    (dest / "lean-toolchain").write_text(f"leanprover/lean4:v{version}\n")


def anchor_axioms(case, version, data):
    """The allowance belongs to the same theorem built on the same Lean version."""
    module = CASES[case]["module"]
    name = "Counts.handshakes" if case == "counts" else module + ".ICE4_gap_false"
    [entry] = [e for e in data["declarations"][module] if e["name"] == name]
    before = set(entry["original_axioms"])
    after = set(entry["axioms"])
    need(after == set(data["axioms"][name]) and after <= before <= set(FOUNDATIONS),
         f"unexpected axiom dependency for {name}")
    if case == "counts":
        need(not before, "Counts should have no axioms")
    if version == "4.36.0":
        # Only this pin has a separately distributed declaration map.
        published = read(ROOT / "checked" / case.capitalize() / "proofspeed/declarations.json")
        [expected] = [e for e in published if e["name"] == name]
        need(before == set(expected["axioms_before"]) and after == set(expected["axioms_after"]),
             "different public axiom set from the distributed library")
    return {"name": name, "before": sorted(before), "after": sorted(after)}


def run(case, version, out):
    module = CASES[case]["module"]
    original, _ = prepare(case, out / "upstream")
    left, right = out / "original", out / "library"
    copy_project(original, left, version)
    copy_project(ROOT / "checked" / case.capitalize(), right, version)
    source = module_path(module).with_suffix(".lean")
    need(sha(left / source) == sha(right / "proofspeed/original.txt"), "unmatched source port")
    report = out / "checked.json"
    export = out / "closure.ndjson.gz"
    subprocess.run([ROOT / "bin/proofspeed", "verify-tree", left, module, right,
                    "--engine", "lean4lean", "--engine", "nanoda", "--engine", "leanchecker",
                    "--check", HERE / "consumers" / (case + ".lean"), "--json", report, "--export", export],
                   check=True)
    data = read(report)
    checks = data["checks"]
    proof = data["axioms"]
    need(data["lean"] == version and data["counts"]["changed"] > 0 and
         all(checks[k]["accepted"] for k in ("leanchecker", "nanoda", "lean4lean")),
         "incomplete independent comparison")
    anchor = anchor_axioms(case, version, data)
    need(digest(gzip.decompress(export.read_bytes())) == checks["export"]["sha256"], "wrong exported bytes")
    need(rollback(right) and not rollback(right) and sha(right / source) == sha(left / source),
         "failed to recover the pinned source")
    return {"original": sha(left / source), "module": module, "anchor": anchor, "changed": data["counts"]["changed"],
            "roots": len(proof), "export_sha256": checks["export"]["sha256"],
            "exported": checks["nanoda"]["declarations"], "axioms": sorted(set().union(*proof.values())),
            "checkers": data["checkers"], "rollback": True}


def validate_ports(record):
    need(record["source_run"].isdecimal() and re.fullmatch(r"[0-9a-f]{40}", record["commit"]),
         "unidentified toolchain check")
    hosts = {"macos-15": ("Darwin", "arm64"), "ubuntu-24.04": ("Linux", "x86_64")}
    need(set(record["jobs"]) == {f"{host} / {v}" for host in hosts for v in PINS},
         "missing toolchain checks")
    comparison = {}
    for label, job in record["jobs"].items():
        host, version = label.split(" / ")
        need(job["version"] == version and (job["system"], job["machine"]) == hosts[host] and
             job["commit"] == record["commit"] and set(job["proofs"]) == {"counts", "raft"},
             "incorrect host or source checkout")
        for case, proof in job["proofs"].items():
            package = ROOT / "checked" / case.capitalize() / "proofspeed"
            checks = proof["checkers"]
            need(set(checks) == {"leanchecker", "lean4lean", "nanoda"} and
                 all(re.fullmatch(r"[0-9a-f]{64}", value) for value in checks.values()),
                 "missing independent binary")
            need(proof["module"] == CASES[case]["module"] and proof["original"] == sha(package / "original.txt")
                 and proof["changed"] > 0 and proof["exported"] >= proof["roots"] > 0 and
                 proof["rollback"] is True and set(proof["axioms"]) <= set(FOUNDATIONS) and
                 re.fullmatch(r"[0-9a-f]{64}", proof["export_sha256"]), "unrelated source port")
            anchor = proof["anchor"]
            row = {"name": anchor["name"], "axioms": anchor["after"], "original_axioms": anchor["before"]}
            result = anchor_axioms(case, version, {"axioms": {row["name"]: row["axioms"]},
                                                  "declarations": {proof["module"]: [row]}})
            need(result == anchor, "incorrect root axiom record")
            if version == "4.36.0":
                measured = read(package / "report.json")["verification"]["candidate"][0]["export"]
                need(proof["export_sha256"] == measured["sha256"], "different release closure")
            comparable = {k: v for k, v in proof.items() if k != "checkers"}
            need(comparison.setdefault((case, version), comparable) == comparable,
                 "different proof or exported bytes across platforms")


def collect(run):
    meta = api(f"actions/runs/{run}")
    need(meta["path"] == ".github/workflows/toolchains.yml" and meta["head_branch"] == "main" and
         meta["event"] == "workflow_dispatch" and meta["conclusion"] == "success", "unexpected run")
    record = {"source_run": str(run), "commit": meta["head_sha"], "jobs": {}}
    for job, data in fetch(run, ROOT / ".work/records"):
        need(job["ref"] == record["commit"] and job["name"] not in record["jobs"], "duplicate or wrong job")
        record["jobs"][job["name"]] = {"job_id": job["id"], **data["portable"]}
    validate_ports(record)
    target = ROOT / "results/toolchains.json"
    need(not target.exists() or read(target) == record, "another toolchain check is already recorded")
    save(target, record)
    print("Verified", len(record["jobs"]), "toolchain and platform combinations")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("version", nargs="?", choices=list(PINS))
    cli.add_argument("work", nargs="?", type=Path)
    cli.add_argument("--collect", type=int)
    args = cli.parse_args()
    if args.collect:
        if args.version or args.work:
            cli.error("collect a run or run the local test")
        collect(args.collect)
        sys.exit(0)
    if not args.version or not args.work:
        cli.error("supply a supported Lean release and a new working directory")
    dest = args.work.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    try:
        results = {c: run(c, args.version, dest / c) for c in ("counts", "raft")}
        notice("portable", {"version": args.version, "commit": os.environ.get("GITHUB_SHA"),
                             "system": platform.system(), "machine": platform.machine(), "proofs": results})
    except Exception as exc:
        print("::error title=Toolchain check::" + str(exc)[-1400:].replace("%", "%25").replace("\n", "%0A"))
        raise
