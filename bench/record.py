"""Produce a portable per-run record from a local, non-CI benchmark journal."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.compare import compressed_samples, small_profile
from proofspeed_cli.check import regression
from proofspeed_cli.run import read, save, sha


def record(path, case, packaging):
    row = read(path)
    samples = row["samples"]
    if not samples["original"] or len(samples["original"]) != len(samples["candidate"]):
        raise ValueError("incomplete local run")
    reasons = regression(samples["original"], samples["candidate"])
    if set(reasons) != set(row["reasons"]) or row["accepted"] != (not reasons):
        raise ValueError("performance decision disagrees with the journal")
    metadata = {k: row[k] for k in ["module", "lean", "pins", "host", "cache", "checkers", "proofspeed"]}
    decision = {k: row[k] for k in ["accepted", "reasons", "rounds", "edits", "contract"]}
    decision.update({k: small_profile(row[k]) for k in ["original", "candidate"]})
    return {"schema": 1, "case": case, "environment": metadata, "decision": decision,
            "journal_sha256": sha(path), "packaging": packaging,
            "samples": {k: compressed_samples(v) for k, v in samples.items()}}


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("journal", type=Path)
    cli.add_argument("case")
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--packaging", choices=["emitted", "failed", "unverified"], default="unverified")
    args = cli.parse_args()
    save(args.out, record(args.journal, args.case, args.packaging))
