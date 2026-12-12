"""Check small alternative terms for expensive definitional equalities in both editions."""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from bench.compare import ENGINES, announce, compressed_samples, small_profile
from bench.grh import PIN, diagnostic
from proofspeed_cli.compiler import build_package
from proofspeed_cli.project import Project
from proofspeed_cli.run import Rejected, read, save, sha


class Trace(Project):
    """Make the first failing proposal legible in the Actions log."""

    def run(self, stage, argv, **kw):
        try:
            return super().run(stage, argv, **kw)
        except Rejected as exc:
            if stage in ("compile", "contract") and not getattr(self, "shown_" + stage, False):
                diagnostic(stage, exc)
                setattr(self, "shown_" + stage, True)
            raise


def proof_data(report, names):
    summary = small_profile(report)
    summary["targets"] = {d["name"]: [d["diagnostic"]["allocations"], d["diagnostic"]["unfolds"]]
                          for d in report["profile"]["declarations"]
                          if d["name"] in names and d["diagnostic"]}
    return summary


def summarize(report, out, project, hints, completed, recipe):
    choices = {e["name"] for e in report["edits"]}
    if recipe in {"ext", "lift"}:
        hints = {e["name"]: e["replacement"] for e in report["proposals"]}
    final = {"case": recipe, "selected": recipe, "accepted": completed and report["accepted"],
             "reasons": report["reasons"] + ([] if completed else ["incomplete package"]),
             "original": proof_data(report["original"], hints), "contract": report.get("contract"),
             "tried": sorted(hints), "selected_names": sorted(choices),
             "output_sha256": sha(out / "library" / project.rel.with_suffix(".lean")) if completed else None}
    if recipe in {"ext", "lift"}:
        final["automatic"] = {k: v for k, v in hints.items() if k in choices}
    if "candidate" in report:
        final["candidate"] = proof_data(report["candidate"], hints)
    save(out / "geometry.json", final)
    for variant, rows in report.get("samples", {}).items():
        save(out / (variant + ".json"), compressed_samples(rows))
    announce(recipe, {k: final[k] for k in ["accepted", "reasons", "selected_names", "contract"]})


def attribute(root, project, out):
    for file in ["LICENSE", "NOTICE"]:
        source = root / file
        if not source.is_file():
            source = root.parent / file
        shutil.copyfile(source, out / file)
    (out / "UPSTREAM.txt").write_text(
        f"Adapted by ProofSpeed from {PIN['url']} at {PIN['rev']}, {root.name}/src.\n"
        f"Target {project.module}. See proofspeed/change.diff for all source changes.\n"
        "The package manifest selects only the target and its local imports.\n")


def run(root, out, recipe="pullbacks"):
    if root.name not in PIN["editions"] or subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True).strip() != PIN["rev"]:
        raise ValueError("wrong GRH checkout")
    readable = root.name == "grh"
    module = "Lib.General.Geometry." + ("LineBundles" if readable else "ProjectiveSpace")
    h = HERE / "pullbacks.json"
    # Both editions give the lemmas the same local names under different namespaces.
    hints = {("New." if readable else "") + name: term for name, term in read(h).items()}
    if recipe not in {"pullbacks", "combined", "ext", "lift"} or recipe == "combined" and readable:
        raise ValueError("unsupported recipe")
    extra = {}
    if recipe == "combined":
        term = HERE / "section.lean.in"
        hints["ProjSpace.exists_isHomogCoords"] = term.read_text()
        extra["term_sha256"] = sha(term)
    p = Trace(root, module, 5400)
    out.mkdir(parents=True, exist_ok=True)
    save(out / "screen.json", {"module": module, "edition": root.name, "rev": PIN["rev"],
         "input": sha(p.file), "commit": os.environ.get("GITHUB_SHA"), "selected": recipe, **extra,
         "hints_sha256": sha(h), "workflow_run": os.environ.get("GITHUB_RUN_ID")})
    with tempfile.TemporaryDirectory(dir=root / ".lake", ignore_cleanup_errors=True) as td:
        work = Path(td)
        check = work / "Check.lean"
        check.write_text("".join(f"#check {name}\n#print axioms {name}\n" for name in hints))
        try:
            # The same fixed consumer runs in each comparison. In each automatic
            # experiment no names or terms are supplied to the optimizer.
            modes = {"ext": ["ext"], "lift": ["ext", "lift"]}
            params = {"passes": modes[recipe]} if recipe in modes else {"hints": hints}
            report = build_package(p, out / "library", work, engines=ENGINES,
                                   repeats=5 if recipe in {"combined", "lift"} else 3,
                                   consumer=check, **params)
        except Exception:
            journals = list(work.glob("run-*.json"))
            if journals and "original" in (last := read(journals[-1])):
                summarize(last, out, p, hints, False, recipe)
            raise
        summarize(report, out, p, hints, True, recipe)
        if report["accepted"]:
            attribute(root, p, out / "library")
            (out / "publish").mkdir()
            shutil.make_archive(str(out / "publish" / (root.name + "-" + recipe)), "gztar",
                                root_dir=out, base_dir="library")


if __name__ == "__main__":
    try:
        run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), *sys.argv[3:])
    except Exception as exc:
        diagnostic("pullbacks", exc)
        raise
