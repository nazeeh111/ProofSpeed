"""Test a fixed set of hand-authored proof bodies against a measured GRH hotspot."""
from __future__ import annotations

from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from bench.compare import ENGINES, announce, compressed_samples, small_profile
from bench.grh import PIN, diagnostic
from proofspeed_cli.compiler import build_package
from proofspeed_cli.optimize import annotate, apply, hinted
from proofspeed_cli.project import Build, Project
from proofspeed_cli.run import Rejected, save, sha

MODULE = "Lib.General.Geometry.ProjectiveSpace"
NAME = "ProjSpace.exists_isHomogCoords"


def run(root, out):
    if root.name != "grh-compact" or subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True).strip() != PIN["rev"]:
        raise ValueError("wrong GRH checkout")
    p = Project(root, MODULE, 3600)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root / ".lake", ignore_cleanup_errors=True) as td:
        work = Path(td)
        before = Build(work, p.file, p.cached_olean, p.env, {})
        front, _ = p.source_profile(p.file)
        profile = annotate(p.profile(before), front)
        target = next(d for d in profile["declarations"] if d["name"] == NAME)
        record = {"module": MODULE, "name": NAME, "edition": root.name, "rev": PIN["rev"],
                  "input": sha(p.file), "commit": os.environ.get("GITHUB_SHA"),
                  "original": {"kernel_ns": profile["kernel_ns"],
                               "kernel_allocations": profile["kernel_allocations"],
                               "unfolds": target["diagnostic"]["unfolds"],
                               "value_nodes": target["value_nodes"]},
                  "attempts": {}}
        save(out / "screen.json", record)
        announce("screen.original", record["original"])
        results = []
        for label in ["section", "map", "convert"]:
            term = (HERE / f"{label}.lean.in").read_text()
            attempt = {"term_sha256": sha(HERE / f"{label}.lean.in")}
            record["attempts"][label] = attempt
            try:
                edits = hinted(p.file.read_bytes(), profile, {NAME: term})
                build = p.compile(apply(p.file.read_bytes(), edits), work / label)
                attempt["compile"] = build.compile
                contract = p.compare(before, build)
                if not contract["changed"]:
                    raise Rejected("contract", "no proof change")
                detail = p.profile(build)
                body = next(d for d in detail["declarations"] if d["name"] == NAME)
                attempt.update(status="eligible", changed=contract["changed"], kernel_ns=detail["kernel_ns"],
                               kernel_allocations=detail["kernel_allocations"], value_nodes=body["value_nodes"],
                               unfolds=body["diagnostic"]["unfolds"], axioms=body["axioms"])
                results.append((detail["kernel_allocations"], label, term))
            except Rejected as exc:
                attempt.update(status="rejected", stage=exc.stage)
                diagnostic(label, exc)
            save(out / "screen.json", record)
            announce("screen." + label, attempt)
        if not results or min(results)[0] >= profile["kernel_allocations"]:
            record["outcome"] = "original retained after allocation screen"
            save(out / "screen.json", record)
            return
        _, label, term = min(results)
        record["selected"] = label
        save(out / "screen.json", record)
        decision = build_package(p, out / "library", work / "gate", engines=ENGINES, repeats=3,
                                 consumer=HERE / "Check.lean", hints={NAME: term})
        final = {"case": "geometry", "selected": label, "accepted": decision["accepted"],
                 "reasons": decision["reasons"], "original": small_profile(decision["original"]),
                 "contract": decision.get("contract"), "output_sha256": sha(out / "library" / p.rel.with_suffix(".lean"))}
        if "candidate" in decision:
            final["candidate"] = small_profile(decision["candidate"])
        save(out / "geometry.json", final)
        announce("geometry.gate", final)
        for variant, values in decision.get("samples", {}).items():
            save(out / (variant + ".json"), compressed_samples(values))
            for i, row in enumerate(compressed_samples(values)):
                announce(f"geometry.{variant}.{i+1}", row)


if __name__ == "__main__":
    try:
        run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
    except Exception as exc:
        diagnostic("geometry", exc)
        raise
