"""Rebuild and independently replay one *accepted* GRH module, preserving its pins."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import gzip
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from bench.cases import ROOT
from bench.compare import ENGINES, announce
from bench.evidence import accepted, need
from bench.geometry.pullbacks import attribute
from bench.grh import PIN, diagnostic
from proofspeed_cli.check import check_changed_export, paired, public_roots, regression, tools
from proofspeed_cli.compiler import declaration_map, describe, inspect_source
from proofspeed_cli.optimize import affected, apply, check_hint_ranges, hinted, proposals
from proofspeed_cli.package import emit
from proofspeed_cli.project import Project
from proofspeed_cli.run import digest, read, save, sha
from proofspeed_cli.verify import verify

CASES = ["grh-compact-geometry", "grh-pullbacks", "grh-compact-pullbacks", "grh-compact-combined", "grh-ext", "grh-compact-ext",
         "grh-lift", "grh-compact-lift"]


def footer(name):
    # The manually supplied terms already include an inline notice.
    if name.endswith(("-ext", "-lift")):
        return b"\n-- ProofSpeed modified the pullback proofs. See UPSTREAM.txt and proofspeed/change.diff.\n"
    return b""


def check_distribution(name, source, measured):
    notice = footer(name)
    need(source.endswith(notice) and digest(source[:len(source) - len(notice)]) == measured,
         "distributed proof differs from measured bytes")


def recipe(name):
    file = ROOT / "results/geometry" / (name + ".json")
    doc = read(file)
    info = doc["data"]
    # Read historical decisions without ever using the older rule for a new package.
    samples = accepted(info, 5 if name.endswith(("-combined", "-lift")) else 3, historical=True)
    screen, decision = info["screen"], info["decision"]
    need(screen["edition"] == name.rsplit("-", 1)[0] and screen["rev"] == PIN["rev"], "wrong edition")
    need(screen["input"] == decision["original"]["source"]["sha256"], "wrong original")
    need(screen["selected"] == decision["selected"], "screening choice differs")
    if name.endswith(("-ext", "-lift")):
        hints = decision["automatic"]
        need(set(hints) == set(decision["selected_names"]), "ambiguous automatic edit")
    elif name.endswith("-geometry"):
        term = HERE / (decision["selected"] + ".lean.in")
        need(sha(term) == screen["attempts"][screen["selected"]]["term_sha256"], "term changed")
        hints = {screen["name"]: term.read_text()}
    else:
        terms = HERE / "pullbacks.json"
        need(sha(terms) == screen["hints_sha256"], "pullback hints changed")
        prefix = "New." if screen["edition"] == "grh" else ""
        hints = {prefix + k: v for k, v in read(terms).items()
                 if prefix + k in decision["selected_names"]}
        if name.endswith("-combined") and "ProjSpace.exists_isHomogCoords" in decision["selected_names"]:
            term = HERE / "section.lean.in"
            need(sha(term) == screen["term_sha256"], "section term changed")
            hints["ProjSpace.exists_isHomogCoords"] = term.read_text()
        need(set(hints) == set(decision["selected_names"]), "unrecognized hint")
    need(hints and decision["contract"]["changed"], "missing change")
    return file, doc, samples, hints


def bundle(package, out):
    """Only the distributable tree, never the dependency cache or links."""
    with out.open("xb") as f, gzip.GzipFile(fileobj=f, filename="", mode="wb", mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w") as tar:
            for path in sorted(package.rglob("*")):
                rel = path.relative_to(package)
                need(not path.is_symlink() and not any(p.startswith(".") for p in rel.parts),
                     "unexpected indirect or private file")
                if path.is_dir():
                    continue
                need(path.is_file() and (path.suffix in {".lean", ".txt", ".json", ".toml", ".md", ".diff"}
                     or rel.as_posix() in {"lean-toolchain", "LICENSE", "NOTICE"}), "unexpected file")
                data = path.read_bytes()
                need(not any(b in data for b in [b"/home/runner/", b"/Users/", b"/private/tmp/",
                                                 b"BEGIN PRIVATE KEY"]), "nonportable source")
                info = tarfile.TarInfo("ProofSpeed/" + rel.as_posix())
                info.size = len(data)
                info.mode = 0o644
                tar.addfile(info, io.BytesIO(data))


def check_binaries(data, samples):
    for side in ["original", "candidate"]:
        recorded = samples[side][0]
        fresh = data[side][0]
        need(fresh["export"]["sha256"] == recorded["export"]["sha256"], f"{side} export differs")
        for engine in ["lean4lean", "nanoda"]:
            need(fresh[engine]["declarations"] == recorded[engine]["declarations"], "checker coverage changed")


def distribute(p, name, out, work, receipt, doc, samples, hints, consumer):
    need(not regression(samples["original"], samples["candidate"]), "withheld by release performance guard")
    decision = doc["data"]["decision"]
    raw = p.file.read_bytes()
    need(digest(raw) == decision["original"]["source"]["sha256"], "unmeasured original")
    print("Rebuilding the reference", flush=True)
    old = p.compile(raw, work / "original")
    base = p.json("reference", [p.probe, "compare", p.cached_olean, old.olean])[0]
    need(not base["changed"], "Lake compiled a different reference")
    before = inspect_source(p, old)
    if name.endswith(("-ext", "-lift")):
        passes = ["ext", "lift"] if name.endswith("-lift") else ["ext"]
        edits = proposals(raw, before["profile"], only=set(hints), passes=passes)
        need({e.name: e.replacement for e in edits} == hints, "automatic proof discovery drifted")
    else:
        edits = hinted(raw, before["profile"], hints)
    measured = apply(raw, edits)
    new = measured + footer(name)
    check_distribution(name, new, decision["output_sha256"])
    print("Checking the selected edits", flush=True)
    trial = p.compile(new, work / "candidate")
    if footer(name):
        exact = p.compile(measured, work / "measured")
        need(not p.compare(exact, trial)["changed"], "notice changed the proof")
    contract = p.compare(old, trial)
    need(sorted(contract["changed"]) == sorted(decision["contract"]["changed"])
         and contract["checked"] == decision["contract"]["checked"], "different mathematical change")
    after = inspect_source(p, trial)
    check_hint_ranges(edits, after["profile"])
    roots = public_roots(before["profile"])
    need(roots == public_roots(after["profile"]), "different public theorem sets")
    before["downstream"] = p.downstream(old, consumer)
    after["downstream"] = p.downstream(trial, consumer)
    paths = tools(p, ENGINES)
    print("Replaying all public theorem roots with each engine", flush=True)
    checks = paired(p, {"original": old, "candidate": trial}, roots, paths, 1)
    check_changed_export(checks)
    check_binaries(checks, samples)
    report = {**describe(p), "accepted": True, "reasons": [], "contract": contract,
              "baseline": base, "original": before, "candidate": after, "edits": [asdict(e) for e in edits],
              "affected": affected(before["profile"], set(hints)), "verification_only": True,
              "verification": checks, "checkers": {k: sha(v) for k, v in paths.items()},
              "performance_evidence": {"case": name, "run": doc["source_run"], "sha256": sha(receipt),
                                       "ref": doc["data"]["screen"]["commit"],
                                       "measured_source": decision["output_sha256"],
                                       "release_notice_bytes": len(footer(name))}}
    report["declarations"] = declaration_map(report)
    target = out / "package"
    print("Staging and comparing the entire local import closure", flush=True)
    emit(p, report, raw, new, target, trial, consumer)
    attribute(p.path, p, target)
    for f in ["ATTRIBUTION.md", "REFERENCES.md"]:
        if (p.path / f).is_file():
            shutil.copyfile(p.path / f, target / f)
    archive = out / (name + ".tar.gz")
    bundle(target, archive)
    return {"package": name, "archive": archive.name, "archive_sha256": sha(archive),
            "received_source": sha(receipt), "source_run": doc["source_run"],
            "package_run": os.environ.get("GITHUB_RUN_ID"), "packager": os.environ.get("GITHUB_SHA"),
            "module": p.module, "contract": contract, "local_modules": len(report["staged"]["checked"]),
            "measured_sha256": digest(measured), "notice_bytes": len(footer(name)),
            "source_sha256": digest(new), "export_sha256": checks["candidate"][0]["export"]["sha256"],
            "axioms": checks["candidate"][0]["export"]["axioms"], "roots": len(roots),
            "lean4lean": checks["candidate"][0]["lean4lean"]["declarations"],
            "nanoda": checks["candidate"][0]["nanoda"]["declarations"],
            "nanoda_printer_errors": checks["candidate"][0]["nanoda"]["pretty_printer_errors"],
            "leanchecker": checks["candidate"][0]["leanchecker"]["accepted"]}


def downstream(p, src, out):
    """Compile a real, unedited direct importer against only the distributed local objects."""
    clients = {"Lib.General.Geometry.ProjectiveSpace": "Lib.General.Geometry.TensorPowers",
               "Lib.General.Geometry.LineBundles": "Lib.General.Geometry.ProjectiveSpace"}
    client = Project(p.path, clients[p.module], p.timeout)
    package = Project(src, p.module, p.timeout)
    package.require_resolution(p.module, package.cached_olean, package.env, out)
    obj = out / client.rel.with_suffix(".olean")
    obj.parent.mkdir(parents=True, exist_ok=True)
    _, cost = client.run("real-downstream", [client.bin / "lean", "-j1", *client.flags,
                       *["-D" + arg for arg in client.args], "-R", client.path / client.src,
                       "-o", obj, client.file], env=package.env)
    proof, _ = client.json("downstream-contract", [client.probe, "compare", client.cached_olean, obj],
                           env=package.env)
    need(not proof["changed"], "replayed downstream proofs differ")
    return {"module": client.module, "sha256": sha(client.file), "contract": proof, "process": cost}


def main(a):
    receipt, doc, samples, hints = recipe(a.name)
    screen = doc["data"]["screen"]
    root = a.project.resolve()
    need(root.name == screen["edition"] and subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, text=True).strip() == PIN["rev"], "wrong checkout")
    project = Project(root, screen["module"], 5400)
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=root / ".lake", ignore_cleanup_errors=True) as td:
        work = Path(td)
        consumer = work / "Check.lean"
        consumer.write_text("".join(f"#check {n}\n#print axioms {n}\n" for n in sorted(hints)))
        if a.package:
            # A newly extracted source distribution. Reuse the verified external
            # Mathlib store. No local module or cache comes from the original.
            src = a.package.resolve()
            (src / ".lake").mkdir()
            (src / ".lake/packages").symlink_to(root / ".lake/packages", target_is_directory=True)
            result = verify(project, src, work, ENGINES, consumer)
            check = result["checks"]
            released = (src / project.rel.with_suffix(".lean")).read_bytes()
            check_distribution(a.name, released, doc["data"]["decision"]["output_sha256"])
            need(result["emitted"] == digest(released), "different package")
            need(check["export"]["sha256"] == samples["candidate"][0]["export"]["sha256"],
                 "different export after download")
            notice = {"name": a.name, "source_sha256": result["emitted"],
                      "downstream": downstream(project, src, out),
                      "export_sha256": check["export"]["sha256"], "local_modules": len(result["contract"]),
                      "roots": len(result["axioms"]), "nanoda": check["nanoda"]["declarations"],
                      "lean4lean": check["lean4lean"]["declarations"], "leanchecker": check["leanchecker"]["accepted"]}
        else:
            notice = distribute(project, a.name, out, work, receipt, doc, samples, hints, consumer)
        save(out / "verification.json", notice)
        announce("GRH package", notice)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("name", choices=CASES)
    cli.add_argument("project", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--package", type=Path)
    try:
        main(cli.parse_args())
    except Exception as exc:
        diagnostic("GRH package", exc)
        raise
