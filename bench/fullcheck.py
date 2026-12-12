"""Cold install, recompile, compare and independently replay complete GRH archives."""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.bundles import counts, verify_archive
from bench.cases import ROOT
from bench.collect import REPO, api, digest, fetch
from bench.evidence import need
from bench.export_pairs import slowdowns as export_slowdowns
from bench.checker_pairs import slowdowns as checker_slowdowns
from bench.geometry.standalone import check_roots, smoke
from bench.graph import tracked
from bench.grh import diagnostic
from bench.interfaces import compare
from bench.projects import project_runs
from bench.paired import slowdowns
from bench.receipts import notice
from bench.whole import PIN, STATEMENTS, TARGET, plan
from proofspeed_cli.check import independent, tools
from proofspeed_cli.inspect import replay_tree
from proofspeed_cli.package import rollback
from proofspeed_cli.project import Build, Project
from proofspeed_cli.run import read, save, sha

FOLDER = ROOT / "results/full-libraries"


def resolve(edition, runs):
    cases = [p for p in runs.values() if p["build"]["recipe"] == edition + "-lift"]
    need(len(cases) == 1 and "library" in cases[0] and "nanoda" in cases[0],
         "missing complete package or measured five-root export")
    return cases[0]


def retrieve(parts, out, *, reference=False):
    rec = parts["library"]
    ed = rec["edition"]
    for tag, run in [("library", rec["source_run"]), ("objects", rec["build_run"])]:
        if tag == "objects" and not reference:
            continue
        need(run.isdecimal(), "unexpected artifact identity")
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            subprocess.run(["gh", "run", "download", run, "-R", REPO,
                            "-n", ed + "-" + tag, "-D", tmp], check=True)
            if tag == "library":
                file = Path(tmp) / rec["library"]["archive"]
                verify_archive(file, rec)
                need(read(Path(tmp) / "library.json") == rec, "different assembly record")
                need(not (out / file.name).exists(), "already downloaded")
                file.rename(out / file.name)
            else:
                state = Path(tmp) / "state.json"
                cache = Path(tmp) / "objects.tar.zst"
                need(sha(state) == parts["build"]["state_sha256"] and
                     sha(cache) == parts["build"]["objects_sha256"] == read(state)["objects_sha256"],
                     "wrong reference build")
                dest = out / "reference"
                dest.mkdir()
                subprocess.run(["tar", "--zstd", "-xf", cache, ".lake/build/lib/lean"], cwd=dest, check=True)


def unpack(archive, out, record):
    # Exact module allowlist, no indirect entries, byte and content checks first.
    verify_archive(archive, record)
    dest = out / "ProofSpeed"
    dest.mkdir()
    with tarfile.open(archive, "r:gz") as tar:
        for item in tar:
            target = out / item.name
            need(item.isfile() and target.resolve().is_relative_to(dest.resolve()), "untrusted archive path")
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as f:
                shutil.copyfileobj(tar.extractfile(item), f)
    return dest


def install(home, ed):
    need(not (home / ".lake").exists(), "full package already built")
    pins = {k: sha(home / k) for k in ("lean-toolchain", "lakefile.toml", "lake-manifest.json")}
    start = time.monotonic_ns()
    smoke(home, "exe", "cache", "get")
    _, base, rest = plan(ed)
    order = base + rest
    for i in range(0, len(order), 32):
        smoke(home, "build", *["+" + name for name in order[i:i+32]])
        print("Built", min(len(order), i+32), "of", len(order), flush=True)
    smoke(home, "build")
    need(all(sha(home / k) == v for k, v in pins.items()), "package pins changed during build")
    return time.monotonic_ns() - start


def consumer(home, entries, terms):
    checks = [{"name": r["name"], "axioms_after": r["axioms"]} for r in entries]
    src = home / "proofspeed/Check.lean"
    text = smoke(home, "env", "lean", "proofspeed/Check.lean")
    need(check_roots(text, src, checks) == list(STATEMENTS), "wrong built-in consumer")
    with tempfile.TemporaryDirectory(dir=home.parent) as name:
        client = Path(name)
        (client / ".lake").mkdir()
        (client / ".lake/packages").symlink_to(home / ".lake/packages", target_is_directory=True)
        shutil.copyfile(home / "lean-toolchain", client / "lean-toolchain")
        (client / "lakefile.toml").write_text(
            'name = "UseGRH"\ndefaultTargets = ["Client"]\n\n[[require]]\nname = "GRH"\n'
            'path = "../ProofSpeed"\n\n[[lean_lib]]\nname = "Client"\n')
        use = client / "Client.lean"
        use.write_text(src.read_text() + "".join(f"#print axioms {name}\n" for name in terms))
        smoke(client, "build")
        deps = smoke(client, "env", "lean", "--deps", "Client.lean")
        need((home / ".lake/build/lib/lean/Main.olean").resolve() in {
            (client / item).resolve() for item in deps.splitlines() if item.endswith(".olean")},
             "external client did not use the archive")
        text = smoke(client, "env", "lean", "Client.lean")
        return check_roots(text, use, checks)


def verify_index(entries, actual):
    need(actual.keys() == entries.keys(), "different installed modules")
    for name, records in entries.items():
        fresh = {r["name"]: r for r in actual[name]}
        need(len(fresh) == len(records) and fresh.keys() == {r["name"] for r in records},
             "different installed declarations")
        for expected in records:
            new = fresh[expected["name"]]
            need(all(expected[k] == v for k, v in new.items()),
                 f"different inventory entry in {name} for {expected['name']}")


def terms(parts):
    return sorted(parts["interfaces"]["interfaces"]["changes"][TARGET[parts["build"]["edition"]]]["changed"])


def validate(receipt, parts, *, structure=True):
    rec = parts["library"]
    info = rec["library"]
    checks = receipt["checks"]
    need(receipt["edition"] == rec["edition"] and receipt["archive_sha256"] == info["archive_sha256"]
         and receipt["library_run"] == rec["source_run"] and receipt["counts"] == info["counts"] and
         checks == list(STATEMENTS) + terms(parts) and receipt["clean_install_ns"] > 0 and
         receipt["rollback"] is True, "invalid complete installation")
    if structure:
        need(receipt["structural_entries"] == info["counts"]["declarations"], "missing structural comparison")
    observed = receipt["independent"]
    expected = parts["nanoda"]["result"]
    for key in ("export", "nanoda"):
        row = observed[key]
        need(row["exit_code"] == 0 and row["peak_rss_bytes"] > 0 and row["wall_ns"] > 0,
             "independent check missing")
    need(observed["export"]["roots"] == PIN["roots"] and
         observed["export"]["sha256"] == expected["export"]["sha256"] and
         observed["export"]["declaration_count"] == observed["nanoda"]["declarations"] ==
         expected["nanoda"]["declarations"] and observed["nanoda"]["accepted"] is True and
         observed["nanoda"]["pretty_printer_errors"] == 0 and
         observed["nanoda"]["axioms"] == observed["export"]["axioms"] == expected["nanoda"]["axioms"],
         "full release export or independent replay differs from measured rewrite")
    need(receipt["graph"]["process"]["exit_code"] == 0 and receipt["graph"]["kernel_ns"] > 0 and
         receipt["graph"]["process"]["peak_rss_bytes"] > 0 and
         receipt["graph"]["kernel_allocations"] > 0, "missing stock replay")


def check(parts, out, archive, *, reference):
    rec = parts["library"]
    ed = rec["edition"]
    home = unpack(archive, out, rec)
    elapsed = install(home, ed)
    index = read(home / "proofspeed/declarations.json")
    names = terms(parts)
    checks = consumer(home, index["Main"] + index[TARGET[ed]], names)
    p = Project(home, "Main", 18_000, build=False)
    p.require_resolution("Main", p.cached_olean, p.env, out)
    structural = None
    if reference:
        old, new = [root / ".lake/build/lib/lean" for root in [out / "reference", home]]
        _, base, rest = plan(ed)
        comparison = compare(p, old, new, base + rest)
        need(not comparison["changes"], "installed proof differs from the measured build")
        structural = comparison["checked"]
        print("Compared", structural, "entries against the measured build", flush=True)
    replay = replay_tree(p, tracked(ed), declarations=True)
    tree = replay["tree"]
    verify_index(index, tree["declarations"])
    need(tree["used_by"] == parts["graph"]["tree"]["used_by"], "different root reachability")
    print("Replayed and indexed", tree["count"], "local declarations", flush=True)
    with tempfile.TemporaryDirectory(dir=out) as folder:
        build = Build(Path(folder), p.file, p.cached_olean, p.env, {})
        result = independent(p, build, PIN["roots"], tools(p, ["nanoda"]))
    receipt = {"edition": ed, "source_run": os.environ.get("GITHUB_RUN_ID"), "commit": os.environ.get("GITHUB_SHA"),
               "library_run": rec["source_run"], "archive_sha256": sha(archive), "checks": checks,
               "counts": counts(index), "clean_install_ns": elapsed, "structural_entries": structural,
               "graph": {"process": replay["process"], "kernel_ns": tree["kernel_ns"],
                         "kernel_allocations": tree["kernel_allocations"]},
               "rollback": rollback(home) and not rollback(home), "independent": result}
    validate(receipt, parts, structure=reference)
    save(out / "installation.json", receipt)
    notice("full-install", {"digest": digest(receipt), "record": receipt})


def collect(run):
    meta = api(f"actions/runs/{run}")
    need(meta["path"] == ".github/workflows/full-package.yml" and meta["head_branch"] == "main"
         and meta["event"] == "workflow_dispatch" and meta["conclusion"] == "success", "unexpected job")
    [(job, rows)] = list(fetch(run, ROOT / ".work/records"))
    packet = rows["full-install"]
    rec = packet["record"]
    need(str(run) == rec["source_run"] and meta["head_sha"] == job["ref"] == rec["commit"] and
         digest(rec) == packet["digest"], "full installation identity mismatch")
    parts = resolve(rec["edition"], project_runs())
    validate(rec, parts)
    path = FOLDER / (rec["edition"] + ".json")
    need(not path.exists() or read(path) == rec, "a different installation is already registered")
    save(path, rec)
    print(rec["edition"], rec["checks"], rec["independent"]["nanoda"]["declarations"])


def rejection(parts):
    rec = parts["library"]
    return {"status": "rejected", "edition": rec["edition"], "library_run": rec["source_run"],
            "archive_sha256": rec["library"]["archive_sha256"],
            "source_run": os.environ.get("GITHUB_RUN_ID"), "commit": os.environ.get("GITHUB_SHA"),
            "reason": "Complete package failed cold installation or verification"}


def validate_rejection(receipt, parts):
    expected = {**rejection(parts), "source_run": receipt["source_run"], "commit": receipt["commit"]}
    need(expected == receipt and re.fullmatch(r"[1-9][0-9]*", receipt["source_run"]) and
         re.fullmatch("[0-9a-f]{40}", receipt["commit"]), "unrelated installation rejection")


def collect_rejection(run):
    """Only record a finished, explicitly selected rejection from the actual check.

    Queued, cancelled, timed out or otherwise inconclusive work is not a veto.
    """
    meta = api(f"actions/runs/{run}")
    need(meta["path"] == ".github/workflows/full-package.yml" and meta["event"] == "workflow_dispatch"
         and meta["head_branch"] == "main" and meta["status"] == "completed" and
         meta["conclusion"] == "failure", "not a completed installation failure")
    [job] = api(f"actions/runs/{run}/jobs")["jobs"]
    need(job["conclusion"] == "failure" and any(s["conclusion"] == "failure" and
         s["name"].startswith("Build from an empty package cache") for s in job["steps"]),
         "not a package verification failure")
    [rec] = [json.loads(a["message"]) for a in api(f"check-runs/{job['id']}/annotations?per_page=100")
             if a["title"] == "ProofSpeed full-rejection" and a["annotation_level"] == "notice"]
    need(rec["source_run"] == str(run) and rec["commit"] == meta["head_sha"] == job["head_sha"],
         "wrong rejection identity")
    validate_rejection(rec, resolve(rec["edition"], project_runs()))
    path = FOLDER / (rec["edition"] + ".json")
    need(not path.exists() or read(path) == rec, "conflicting installation decision")
    save(path, rec)


def selection(runs=None):
    result, vetoes = {}, {}
    if runs is None:
        runs = project_runs()
    files = {file.stem: read(file) for file in sorted(FOLDER.glob("*.json"))}
    need(files.keys() <= TARGET.keys(), "unexpected installation record")
    for edition in TARGET:
        candidates = [r for r in runs.values() if r["build"]["recipe"] == edition + "-lift"]
        need(len(candidates) <= 1, "ambiguous complete build")
        if not candidates:
            need(edition not in files, "no build for recorded installation")
            continue
        parts = candidates[0]
        name = edition + "-full.tar.gz"
        trials, issues = {}, []
        for role, key, guard in (("pairs", "pairs_run", slowdowns),
                                 ("export_pairs", "exports_run", export_slowdowns),
                                 ("checker_pairs", "checker_run", checker_slowdowns)):
            if role in parts:
                trials[key] = parts[role]["source_run"]
                issues += guard(parts[role])
        if "checker_partial" in parts:
            need("checker_pairs" not in parts, "conflicting checker outcomes")
            partial = parts["checker_partial"]
            trials["incomplete_checker_run"] = partial["source_run"]
            issues += checker_slowdowns(partial)
        receipt = files.get(edition)
        if receipt is not None:
            case = resolve(edition, runs)
            if receipt.get("status") == "rejected":
                validate_rejection(receipt, case)
                issues.append(receipt["reason"])
                trials["rejected_run"] = receipt["source_run"]
            else:
                validate(receipt, case)
        if issues:
            vetoes[name] = {**trials, "reasons": issues,
                            "original": f"https://github.com/lsernau/grh-lean/tree/{PIN['rev']}/{edition}"}
        elif receipt is not None and {"pairs", "export_pairs", "checker_pairs"} <= parts.keys():
            result[name] = {"assembly": parts["library"], "installation": receipt, **trials}
    return result, vetoes


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", choices=list(TARGET))
    mode.add_argument("--check", choices=list(TARGET))
    mode.add_argument("--fetch", action="store_true")
    mode.add_argument("--collect", nargs="+", type=int)
    mode.add_argument("--collect-rejection", type=int)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--public", action="store_true")
    args = parser.parse_args()
    case = None
    try:
        if args.collect_rejection:
            collect_rejection(args.collect_rejection)
        elif args.collect:
            for run in args.collect:
                collect(run)
        elif args.fetch:
            runs = project_runs()
            for value in selection(runs)[0].values():
                retrieve(resolve(value["assembly"]["edition"], runs), args.out.resolve())
        else:
            case = resolve(args.prepare or args.check, project_runs())
            folder = args.out.resolve()
            if args.prepare:
                folder.mkdir(parents=True, exist_ok=False)
                retrieve(case, folder, reference=True)
            else:
                check(case, folder, folder / case["library"]["library"]["archive"], reference=not args.public)
    except Exception as exc:
        if args.check and not args.public and case is not None:
            notice("full-rejection", rejection(case))
        diagnostic("full library", exc)
        raise
