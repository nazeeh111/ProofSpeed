"""Rebuild an accepted *recorded* rewrite and recheck it on the release host.

No local performance decision is overwritten. The output records the originating
benchmark, its threshold decision and the new platform's correctness checks.
"""
from __future__ import annotations

import argparse
import gzip
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.cases import CASES, HERE, attribute, prepare
from bench.compare import ENGINES
from proofspeed_cli.check import check_changed_export, paired, public_roots, regression, tools
from proofspeed_cli.compiler import declaration_map, describe, inspect_source
from proofspeed_cli.optimize import Edit, apply
from proofspeed_cli.package import emit
from proofspeed_cli.project import Project
from proofspeed_cli.run import Rejected, digest, read, save, sha


def reproduce(case, record, out, work, checkout=None):
    doc = read(record)
    data = doc["data"]
    decision = data["decision"]
    env = data["environment"]
    if (env["case"] != case or env["input"] != CASES[case] or not decision["accepted"]
            or decision["reasons"] or not data["package_check"]):
        raise Rejected("evidence", "case does not have a checked acceptance")
    samples = {n: data["blocks"][n]["measurements"] for n in ["original", "candidate"]}
    check_changed_export(samples)
    if len(samples["original"]) < 3 or regression(samples["original"], samples["candidate"]):
        raise Rejected("evidence", "recorded performance does not clear the gate")
    for rows in samples.values():
        for row in rows:
            if any(not row[k]["accepted"] for k in ENGINES):
                raise Rejected("evidence", "incomplete checker record")
    work.mkdir(parents=True, exist_ok=True)
    root, upstream = prepare(case, work, checkout)
    module = CASES[case]["module"]
    consumer = HERE / "consumers" / (case + ".lean")
    p = Project(root, module, 1800)
    if p.pin_hashes != env["pins"]:
        raise Rejected("pins", "source package configuration differs from measured package")
    before = p.file.read_bytes()
    edited = apply(before, [Edit(**e) for e in data["edits"]])
    if digest(before) != decision["original"]["source"]["sha256"] or digest(edited) != decision["output_sha256"]:
        raise Rejected("evidence", "rewrite does not reproduce the accepted bytes")
    notice = b""
    if case != "counts":
        notice = ("\n-- Modified by ProofSpeed. The proof edits are listed in proofspeed/change.diff.\n"
                  "-- Original source, revision and licensing details are in UPSTREAM.txt.\n").encode()
    after = edited + notice
    engines = tools(p, ENGINES)
    with tempfile.TemporaryDirectory(dir=work, ignore_cleanup_errors=True) as tmp:
        d = Path(tmp)
        print("Recompiling", case, flush=True)
        old = p.compile(before, d / "before")
        new = p.compile(after, d / "after")
        baseline, _ = p.json("baseline", [p.probe, "compare", p.cached_olean, old.olean])
        if baseline["changed"]:
            raise Rejected("baseline", "different Lake target")
        if notice:
            measured = p.compile(edited, d / "measured")
            if p.compare(measured, new)["changed"]:
                raise Rejected("license", "attribution affected the proof")
        contract = p.compare(old, new)
        if not contract["changed"] or sorted(contract["changed"]) != sorted(decision["changed"]):
            raise Rejected("evidence", "changed declarations disagree with the receipt")
        report = describe(p)
        report.update(accepted=True, reasons=[], contract=contract, edits=data["edits"], baseline=baseline,
                      performance_evidence={"case": case, "run": doc["source_run"], "ref": env["commit"],
                                            "sha256": sha(record), "measured_source": digest(edited),
                                            "release_notice_bytes": len(notice)},
                      verification_only=True)
        report["original"] = inspect_source(p, old)
        report["candidate"] = inspect_source(p, new)
        report["original"]["downstream"] = p.downstream(old, consumer)
        report["candidate"]["downstream"] = p.downstream(new, consumer)
        roots = public_roots(report["original"]["profile"])
        if roots != public_roots(report["candidate"]["profile"]):
            raise Rejected("root", "public roots differ")
        print("Replaying", case, "with", list(engines), flush=True)
        replayed = paired(p, {"original": old, "candidate": new}, roots, engines, 1)
        check_changed_export(replayed)
        report["verification"] = replayed
        report["checkers"] = {k: sha(v) for k, v in engines.items()}
        report["declarations"] = declaration_map(report)
        emit(p, report, before, after, out, new, consumer)
        attribute(case, out, upstream)
        export = new.home / "closure.ndjson"
        target = work / (case + ".ndjson.gz")
        with export.open("rb") as f, target.open("wb") as out_stream:
            with gzip.GzipFile(filename="", mode="wb", fileobj=out_stream, mtime=0) as gz:
                shutil.copyfileobj(f, gz)
        if digest(gzip.decompress(target.read_bytes())) != replayed["candidate"][0]["export"]["sha256"]:
            raise Rejected("archive", "export did not round-trip")
        print(case, sha(target), contract, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("case", choices=CASES)
    cli.add_argument("receipt", type=Path)
    cli.add_argument("--checkout", type=Path)
    cli.add_argument("--out", required=True, type=Path)
    cli.add_argument("--work", required=True, type=Path)
    args = cli.parse_args()
    reproduce(args.case, args.receipt, args.out.resolve(), args.work.resolve(), args.checkout)
