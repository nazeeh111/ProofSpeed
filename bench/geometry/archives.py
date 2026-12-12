"""Bind a checked Mathlib library to its measured proof and hosted build.

Only the package file named in a reviewed, committed receipt may enter the
release. The build job receives a read-only Actions token for retrieval.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bench.cases import ROOT
from bench.collect import REPO, api
from bench.evidence import need
from bench.geometry.rebuild import CASES, check_distribution, footer, recipe
from proofspeed_cli.check import regression
from proofspeed_cli.run import digest, read, save, sha

FOLDER = ROOT / "results/packages"


def binding(info):
    name = info["package"]
    need(name in CASES and info["archive"] == name + ".tar.gz", "unexpected package")
    file, doc, samples, _ = recipe(name)
    d = doc["data"]["decision"]
    need(re.fullmatch("[a-f0-9]{64}", info["archive_sha256"]) and
         re.fullmatch("[a-f0-9]{40}", info["packager"]) and
         str(info["package_run"]).isdigit(), "invalid build identity")
    need(info["received_source"] == sha(file) and info["source_run"] == doc["source_run"],
         "wrong source receipt")
    need(info["module"] == doc["data"]["screen"]["module"] and
         info.get("measured_sha256", info["source_sha256"]) == d["output_sha256"] and
         info.get("notice_bytes", 0) == len(footer(name)) and
         (footer(name) or info["source_sha256"] == d["output_sha256"]) and info["local_modules"] > 0,
         "module or source differs from gate")
    need(info["contract"]["checked"] == d["contract"]["checked"] and
         sorted(info["contract"]["changed"]) == sorted(d["contract"]["changed"]), "wrong change")
    for row in samples["candidate"]:
        need(row["export"]["sha256"] == info["export_sha256"] and
             row["nanoda"]["declarations"] == info["nanoda"] and
             row["lean4lean"]["declarations"] == info["lean4lean"], "recheck differs from trial")
    need(info["leanchecker"] is True and info["nanoda_printer_errors"] == 0 and
         info["roots"] > 0, "missing clean closure checks")
    return info


def package_job(run):
    meta = api(f"actions/runs/{run}")
    need(meta["path"] == ".github/workflows/grh-package.yml" and meta["head_branch"] == "main"
         and meta["event"] == "workflow_dispatch" and meta["conclusion"] == "success",
         "expected a successful manual GRH package build on main")
    jobs = api(f"actions/runs/{run}/jobs")["jobs"]
    need(len(jobs) == 1 and jobs[0]["conclusion"] == "success", "invalid check job")
    receipts = [json.loads(r["message"]) for r in api(f"check-runs/{jobs[0]['id']}/annotations?per_page=100")
                if r["title"] == "ProofSpeed GRH package" and r["annotation_level"] == "notice"]
    need(len(receipts) == 1, "missing package receipt")
    return meta["head_sha"], receipts[0]


def collect(run):
    commit, record = package_job(run)
    info = binding(record)
    need(commit == info["packager"] and str(run) == str(info["package_run"]),
         "job identity mismatch")
    file = FOLDER / (info["package"] + ".json")
    need(not file.exists() or read(file) == info, "another package is already recorded")
    save(file, info)
    print(file.name, info["archive_sha256"], flush=True)


def recorded():
    result = {}
    for path in sorted(FOLDER.glob("*.json")):
        info = binding(read(path))
        need(path.stem == info["package"], "incorrect package filename")
        result[info["archive"]] = info
    return result


def withheld():
    """Retain every original trial but exclude a consistently slower variant."""
    result = {}
    for path in sorted((ROOT / "results/geometry").glob("*.json")):
        if not (read(path)["data"].get("decision") or {}).get("accepted"):
            continue
        _, _, samples, _ = recipe(path.stem)
        reasons = regression(samples["original"], samples["candidate"])
        if reasons:
            result[path.stem] = reasons
    return result


def registered():
    excluded = withheld()
    return {key: item for key, item in recorded().items() if item["package"] not in excluded}


def validate_import(info, record):
    client = record["downstream"]
    edition = info["package"].rsplit("-", 1)[0]
    files = read(ROOT / "results/grh/sources.json")["editions"][edition]["modules"]
    source = files[client["module"]]
    need(info["package"] == record["name"] and info["module"] in source["imports"] and
         source["sha256"] == client["sha256"], "not the original importer")
    need(all(info[k] == record[k] for k in ("source_sha256", "export_sha256", "lean4lean",
                                             "leanchecker", "nanoda", "local_modules", "roots")),
         "downstream trial verified a different package")
    need(client["contract"]["changed"] == [] and client["contract"]["checked"] > 0 and
         client["process"]["exit_code"] == 0 and client["process"]["peak_rss_bytes"] > 0 and
         client["process"]["wall_ns"] > 0, "incomplete downstream check")
    need(record["archive_sha256"] == info["archive_sha256"] and str(record["import_run"]).isdigit()
         and re.fullmatch("[0-9a-f]{40}", record["commit"]), "missing identity")
    return record


def collect_import(run):
    commit, record = package_job(run)
    info = recorded()[record["name"] + ".tar.gz"]
    record.update(commit=commit, import_run=run, archive_sha256=info["archive_sha256"])
    validate_import(info, record)
    path = ROOT / "results/imports" / (info["package"] + ".json")
    need(not path.exists() or read(path) == record, "another downstream check is already recorded")
    save(path, record)
    print(record["name"], record["downstream"]["module"], record["downstream"]["contract"])


def downstream_checks(packages):
    return {archive: validate_import(info, read(ROOT / "results/imports" / (info["package"] + ".json")))
            for archive, info in packages.items()}


def validate(path, info, installation=None):
    need(path.is_file() and not path.is_symlink() and sha(path) == info["archive_sha256"],
         "wrong GRH archive digest")
    with tarfile.open(path, "r:gz") as tar:
        files = {}
        for item in tar:
            parts = Path(item.name).parts
            need(item.isfile() and parts[0] == "ProofSpeed" and
                 not any(p.startswith(".") for p in parts), "unexpected archive entry")
            rel = "/".join(parts[1:])
            need(rel not in files, "duplicate archive entry")
            files[rel] = item
        def get(rel):
            return tar.extractfile(files[rel]).read()
        need({"LICENSE", "NOTICE", "UPSTREAM.txt", "lakefile.toml", "lake-manifest.json",
              "proofspeed/change.diff", "proofspeed/Check.lean", "proofspeed/declarations.json"}
             <= files.keys(), "incomplete GRH package")
        need(get("lean-toolchain").strip() == b"leanprover/lean4:v4.35.0", "wrong GRH toolchain")
        if installation:
            need(all(digest(get(f)) == expected for f, expected in installation["pins"].items()) and
                 digest(get("proofspeed/Check.lean")) == installation["consumer_sha256"],
                 "installation pins or client bytes differ from the archive")
        release = json.loads(get("proofspeed/report.json"))
        state = json.loads(get("proofspeed/state.json"))
        check_distribution(info["package"], get(state["file"]),
                           info.get("measured_sha256", info["source_sha256"]))
        need(release["accepted"] is True and not release["reasons"] and
             state["module"] == info["module"] and digest(get(state["file"])) ==
             state["emitted"] == info["source_sha256"] and
             digest(get("proofspeed/original.txt")) == state["original"], "wrong GRH source bytes")
        need(release["verification"]["candidate"][0]["export"]["sha256"] == info["export_sha256"]
             and release["performance_evidence"]["sha256"] == info["received_source"]
             and len(release["staged"]["checked"]) == info["local_modules"], "wrong GRH gate")
        mapping = json.loads(get("proofspeed/declarations.json"))
        need(mapping == release["declarations"] and len(mapping) == info["contract"]["checked"] and
             sorted(r["name"] for r in mapping if r["changed"]) == sorted(info["contract"]["changed"]),
             "incorrect declaration map")


def fetch(out, only=None):
    out.mkdir(parents=True, exist_ok=False)
    selected = registered()
    if only:
        need(only + ".tar.gz" in selected, "package is not registered")
        selected = {only + ".tar.gz": selected[only + ".tar.gz"]}
    for file, info in selected.items():
        with tempfile.TemporaryDirectory(dir=out) as td:
            subprocess.run(["gh", "run", "download", str(info["package_run"]), "-R", REPO,
                            "-n", info["package"], "-D", td], check=True)
            path = Path(td) / file
            validate(path, info)
            path.rename(out / file)
            print("Verified", file, info["archive_sha256"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--collect", type=int)
    mode.add_argument("--collect-import", type=int, nargs="+")
    mode.add_argument("--fetch", type=Path)
    mode.add_argument("--list", action="store_true")
    parser.add_argument("--only", choices=CASES)
    args = parser.parse_args()
    if args.collect:
        collect(args.collect)
    elif args.collect_import:
        for run in args.collect_import:
            collect_import(run)
    elif args.fetch:
        fetch(args.fetch, args.only)
    else:
        print(json.dumps([v["package"] for v in registered().values()]))
