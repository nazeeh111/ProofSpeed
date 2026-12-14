"""Exercise the full graph verifier on an extracted source archive and the pinned original."""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.bundles import client
from bench.cases import ROOT
from bench.checkpoint import RestoredProject
from bench.collect import api, digest, fetch
from bench.evidence import need
from bench.fullcheck import FOLDER, resolve, unpack
from bench.geometry.standalone import smoke
from bench.graph import expected
from bench.projects import project_runs
from bench.receipts import notice
from bench.whole import PIN, plan
from proofspeed_cli.run import read, save, sha
from proofspeed_cli.tree import verify_tree


def change_set(rows):
    return digest({k: sorted(v["changed"]) for k, v in rows.items()})


def released_checks(complete, runs):
    """Bind each shipped full archive to its comparison with the pinned original."""
    checks = {}
    for name, package in complete.items():
        ed = package["assembly"]["edition"]
        record = read(ROOT / "results/distributions" / (ed + ".json"))
        parts = resolve(ed, runs)
        need(name == parts["library"]["library"]["archive"] and
             package["assembly"] == parts["library"], "different complete archive")
        validate(record, parts, package["installation"])
        checks[name] = record
    return checks


def validate(check, parts, assembly):
    record = parts["library"]
    published = record["library"]
    original = record["protocol"]["original"]
    need(check["edition"] == record["edition"] and check["original_run"] == original["run"]
         and check["state_sha256"] == original["state_sha256"] and check["objects"] == record["objects"]["original"]
         and check["archive_sha256"] == published["archive_sha256"] == assembly["archive_sha256"]
         and check["library_run"] == record["source_run"] == assembly["library_run"],
         "unmatched source installation and original")
    need(check["map_checked"] is True and check["counts"] == published["counts"] == assembly["counts"]
         and check["lean"] == PIN["lean"] and check["axioms"] == parts["build"]["main"]["axioms"],
         "different graph, map, types or axiom dependencies")
    need(check["changes"] == change_set(parts["interfaces"]["interfaces"]["changes"])
         and check["consumer_sha256"] == published["client_sha256"], "unexpected proof changes or client")
    need(set(check["checkers"]) == {"nanoda"} and re.fullmatch("[0-9a-f]{64}", check["checkers"]["nanoda"]),
         "missing checker fingerprint")
    for side in ("original", "candidate"):
        r = check["graphs"][side]
        need(r["kernel_ns"] > 0 and r["wall_ns"] >= r["kernel_ns"] and r["peak_rss_bytes"] > 0
             and r["consumer_ns"] > 0, "missing graph check or consumer")
    closure = check["closure"]
    reference = assembly["independent"]
    need(closure["roots"] == sorted(PIN["roots"]) and closure["declarations"] == reference["nanoda"]["declarations"]
         and closure["accepted"] is True and closure["pretty_printer_errors"] == 0 and
         closure["axioms"] == reference["nanoda"]["axioms"] and re.fullmatch("[0-9a-f]{64}", closure["sha256"]),
         "incomplete independent replay")
    if closure["roots"] == reference["export"]["roots"]:
        need(closure["sha256"] == reference["export"]["sha256"], "different export for the same ordered roots")


def run(project, out, state, state_sha, archive):
    ed = state["edition"]
    parts = resolve(ed, project_runs())
    record = parts["library"]
    original = record["protocol"]["original"]
    need(state["source_run"] == original["run"] and state_sha == original["state_sha256"] and
         state["recipe"] == "original", "use the recorded original checkpoint")
    reference = RestoredProject(project, "Main", 18000, expected(ed, "original"))
    need(reference.objects == record["objects"]["original"], "different original object hashes")
    home = unpack(archive, out, record)
    (home / ".lake").mkdir()
    # Share only the external packages. No local olean can come from the reference.
    (home / ".lake/packages").symlink_to(project / ".lake/packages", target_is_directory=True)
    _, base, tail = plan(ed)
    order = base + tail
    for i in range(0, len(order), 32):
        smoke(home, "build", *["+" + name for name in order[i:i+32]])
        print("Built", min(len(order), i+32), "of", len(order), "modules", flush=True)
    consumer = out / "Client.lean"
    consumer.write_text(client().removeprefix("import Main\n"))
    print("Comparing against the original and checking the published map", flush=True)
    result = verify_tree(reference, home, out / "compare", ["nanoda"], consumer,
                         expected_map=home / "proofspeed/declarations.json")
    reference.check_stable()
    graphs = {}
    for side in ("original", "candidate"):
        graph = result["graphs"][side]
        graphs[side] = {"kernel_ns": graph["tree"]["kernel_ns"], "wall_ns": graph["process"]["wall_ns"],
                        "peak_rss_bytes": graph["process"]["peak_rss_bytes"],
                        "consumer_ns": result["consumers"][side]["process"]["wall_ns"]}
    checks = result["checks"]
    summary = {"commit": os.getenv("GITHUB_SHA"), "source_run": os.getenv("GITHUB_RUN_ID"),
               "edition": ed, "lean": result["lean"], "original_run": original["run"],
               "state_sha256": state_sha, "objects": reference.objects, "library_run": record["source_run"],
               "archive_sha256": sha(archive), "map_checked": result["map_checked"], "counts": result["counts"],
               "axioms": {name: sorted(terms) for name, terms in result["axioms"].items()},
               "consumer_sha256": result["consumers"]["candidate"]["sha256"],
               "changes": change_set(result["changes"]),
               "graphs": graphs, "checkers": result["checkers"],
               "closure": {**{k: checks["export"][k] for k in ("sha256", "roots", "bytes")},
                           **{k: checks["nanoda"][k] for k in
                              ("accepted", "axioms", "pretty_printer_errors", "declarations")}}}
    validate(summary, parts, read(FOLDER / (ed + ".json")))
    save(out / "distribution.json", summary)
    notice("distribution", {"record": summary, "digest": digest(summary)})


def collect(source):
    meta = api(f"actions/runs/{source}")
    need(meta["path"] == ".github/workflows/downstream.yml" and meta["event"] == "workflow_dispatch"
         and meta["head_branch"] == "main" and meta["conclusion"] == "success", "incomplete distribution test")
    [(job, messages)] = list(fetch(source, ROOT / ".work/records"))
    receipt = messages["distribution"]
    record = receipt["record"]
    ed = record["edition"]
    need(str(source) == record["source_run"] and job["ref"] == record["commit"] == meta["head_sha"] and
         job["name"] == f"{ed} / original / distribution / part-0" and digest(record) == receipt["digest"],
         "wrong verification run")
    validate(record, resolve(ed, project_runs()), read(FOLDER / (ed + ".json")))
    path = ROOT / "results/distributions" / (ed + ".json")
    need(not path.exists() or record == read(path), "conflicting verification result")
    save(path, record)
    print(ed, record["counts"], record["closure"]["declarations"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--collect", required=True, type=int)
    collect(cli.parse_args().collect)
