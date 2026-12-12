"""Publish the four complete declaration comparisons as data, independently of shipping code."""
from __future__ import annotations

import argparse
import gzip
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.bundles import verify_archive
from bench.collect import REPO
from bench.evidence import need
from bench.fullcheck import retrieve
from bench.projects import inventory_source, project_runs
from proofspeed_cli.check import FOUNDATIONS
from proofspeed_cli.run import digest, read
from proofspeed_cli.tree import counts

PREFIX = "ProofSpeed/maps/"


def index(runs):
    entries = {}
    for parts in runs.values():
        source = inventory_source(parts)
        if source is None:
            continue
        record, info = source
        case = record["recipe"]
        need(re.fullmatch(r"grh(?:-compact)?-(?:lift|pullbacks|combined)", case) and
             case not in entries and record["source_run"].isdecimal(), "bad map identity")
        entries[case] = {"edition": record["edition"], "file": case + ".json",
                         "source_run": record["source_run"], "sha256": info["map_sha256"],
                         "original_run": parts["interfaces"]["reference_run"],
                         "build_run": record["build_run"], "counts": info["counts"],
                         "interface_run": parts["interfaces"]["source_run"]}
    return dict(sorted(entries.items()))


def check_map(raw, info, parts):
    need(digest(raw) == info["sha256"], "declaration map digest mismatch")
    catalog = json.loads(raw)
    graph = {r["module"]: r["count"] for r in parts["graph"]["tree"]["modules"]}
    changes = parts["interfaces"]["interfaces"]["changes"]
    need(catalog.keys() == graph.keys() and counts(catalog) == info["counts"], "wrong map coverage")
    for name, rows in catalog.items():
        need(len(rows) == len({r["name"] for r in rows}) == graph[name], "missing or duplicate local entry")
        need(sorted(r["name"] for r in rows if r["changed"]) ==
             sorted(changes.get(name, {}).get("changed", [])), "wrong changed proof list")
        for r in rows:
            if r["kernel_replayed"]:
                need(set(r["axioms"]) <= set(r["original_axioms"]) <= set(FOUNDATIONS),
                     "invalid map axiom allowance")
            else:
                need(r["axioms"] is None and r["original_axioms"] is None, "runtime axiom claim")
            if r["changed"]:
                need(r["kind"] == "theorem" and r["kernel_replayed"], "unexpected map change")
            else:
                need(r["value_hash"] == r["original_value_hash"], "unreported proof change")


def fetch(root, runs):
    """Only the preparation step needs access to non-release workflow artifacts."""
    dest = root / "maps"
    dest.mkdir()
    for case, info in index(runs).items():
        parts = runs[info["build_run"]]
        record, _ = inventory_source(parts)
        output = dest / info["file"]
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            work = Path(tmp)
            if "library" in record:
                name = record["library"]["archive"]
                source = root / name
                if not source.exists():
                    # A performance veto withholds the sources. Keep the measurements.
                    retrieve(parts, work)
                    source = work / name
                verify_archive(source, record)
                with tarfile.open(source, "r:gz") as tar, output.open("xb") as out:
                    shutil.copyfileobj(tar.extractfile("ProofSpeed/proofspeed/declarations.json"), out)
            else:
                subprocess.run(["gh", "run", "download", info["source_run"], "-R", REPO, "-n",
                                info["edition"] + "-timings", "-D", tmp], check=True)
                need(read(work / "effects.json") == record, "unmatched diagnostics")
                (work / "declarations.json").rename(output)
        check_map(output.read_bytes(), info, parts)
        print("Checked", case, info["counts"]["declarations"], "entries", flush=True)


def bundle(folder, archive, runs):
    entries = index(runs)
    def append(tar, name, raw):
        file = tarfile.TarInfo(PREFIX + name)
        file.size = len(raw)
        tar.addfile(file, io.BytesIO(raw))
    with archive.open("xb") as file, gzip.GzipFile(fileobj=file, filename="", mode="wb", mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w|") as tar:
            append(tar, "index.json", (json.dumps(entries, sort_keys=True, indent=2) + "\n").encode())
            for info in entries.values():
                raw = (folder / info["file"]).read_bytes()
                check_map(raw, info, runs[info["build_run"]])
                append(tar, info["file"], raw)


def verify(archive, runs):
    entries = index(runs)
    wanted = {PREFIX + x["file"]: x for x in entries.values()}
    wanted[PREFIX + "index.json"] = None
    with tarfile.open(archive, "r|gz") as tar:
        for item in tar:
            need(item.isfile() and item.name in wanted and 0 < item.size <= 256 * 2**20,
                 "unexpected declaration map archive member")
            info = wanted.pop(item.name)
            raw = tar.extractfile(item).read()
            if info is None:
                need(json.loads(raw) == entries, "unmatched declaration map index")
            else:
                check_map(raw, info, runs[info["build_run"]])
    need(not wanted, "incomplete declaration map archive")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fetch", type=Path)
    mode.add_argument("--verify", type=Path)
    args = cli.parse_args()
    if args.fetch:
        fetch(args.fetch, project_runs())
    else:
        verify(args.verify, project_runs())
        print("Verified declaration maps against the pinned graph comparisons")
