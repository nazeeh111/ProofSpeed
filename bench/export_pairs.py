"""Compare complete exports and independent checks on the same runner."""
from __future__ import annotations

from pathlib import Path
import tempfile

from bench.collect import digest
from bench.evidence import need
from bench.kernels import check_time
from bench.paired import ORDER, process_guard, protocol
from bench.receipts import notice
from bench.whole import PIN
from proofspeed_cli.check import independent, tools
from proofspeed_cli.project import Build
from proofspeed_cli.run import save, sha

# A large five-root export plus checking the byte stream can exceed 45
# minutes. Three fresh pairs fit one hosted job with the ordering below.
SEQUENCE = ORDER[:6]


def validate(record, before, after):
    spec = protocol(before, after)
    need(record["protocol"] == spec and record["recipe"] == spec["recipe"] and
         record["edition"] == spec["edition"] and record["build_run"] == spec["rewrite"]["run"],
         "unrelated independent experiment")
    need(record["threads"] == 1 and record["page_cache"] == "uncontrolled" and
         tuple(r["side"] for r in record["export_pairs"]) == SEQUENCE, "unpaired export checks")
    for row in record["export_pairs"]:
        part = before if row["side"] == "original" else after
        existing = part["nanoda"]
        new = row["result"]
        need(existing["source_run"] == row["nanoda_run"] and
             existing["binary_sha256"] == record["binary_sha256"], "inconsistent independent checker")
        for phase in ("export", "nanoda"):
            check_time(new[phase])
        for key in ("roots", "sha256", "format", "bytes", "theorem_count", "declaration_count", "axioms"):
            need(new["export"][key] == existing["result"]["export"][key], "different five-root export")
        checked = new["nanoda"]
        need(checked["accepted"] is True and checked["pretty_printer_errors"] == 0 and
             checked["axioms"] == new["export"]["axioms"] and
             checked["declarations"] == new["export"]["declaration_count"], "incomplete independent receipt")


def slowdowns(record):
    if tuple(r["side"] for r in record["export_pairs"]) != SEQUENCE:
        return ["incomplete five-root pairs"]
    issues = []
    for phase in ("export", "nanoda"):
        a, b = ([r["result"][phase] for r in record["export_pairs"] if r["side"] == side]
                for side in ("original", "rewrite"))
        for key, label, pct, floor in (("wall_ns", "time", 10, 5_000_000),
                                      ("peak_rss_bytes", "peak RSS", 5, 1 << 20)):
            issues += process_guard([r[key] for r in a], [r[key] for r in b],
                                    f"five-root {phase} {label}", pct, floor)
    return issues


def emit(data):
    head = {k: v for k, v in data.items() if k != "export_pairs"}
    notice("five-root", {"digest": digest(data), "record": head})
    for i, row in enumerate(data["export_pairs"]):
        notice(f"five-root.{i}", row)


def restore(packets):
    header = packets["five-root"]
    record = {**header["record"], "export_pairs": [packets[f"five-root.{i}"] for i in range(len(SEQUENCE))]}
    need(digest(record) == header["digest"], "independent paired measurement digest mismatch")
    return record


def run(out, record, targets, before, after):
    record.update(export_pairs=[], page_cache="uncontrolled", threads=1)
    for i, side in enumerate(SEQUENCE):
        current = before if side == "original" else after
        p = targets[side]
        tool = tools(p, ["nanoda"])
        checksum = sha(tool["nanoda"])
        need(record.setdefault("binary_sha256", checksum) == checksum ==
             current["nanoda"]["binary_sha256"], "wrong independent binary")
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            obj = Build(Path(tmp), p.file, p.cached_olean, p.env, {})
            result = independent(p, obj, PIN["roots"], tool)
        need(result["export"]["sha256"] == current["nanoda"]["result"]["export"]["sha256"],
             "different export in paired trial")
        row = {"side": side, "nanoda_run": current["nanoda"]["source_run"], "result": result}
        record["export_pairs"].append(row)
        save(out / "exports.json", record)
        print(f"Completed five-root export and replay {i+1} of {len(SEQUENCE)}", flush=True)
    validate(record, before, after)
    emit(record)
