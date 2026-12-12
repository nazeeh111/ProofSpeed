"""Assemble complete, source-only GRH distributions from audited paired builds."""
from __future__ import annotations

import difflib
import json
from pathlib import Path
import shutil
import tarfile
import tomllib

from bench.collect import digest as record_hash
from bench.evidence import need
from bench.geometry.archives import registered
from bench.geometry.rebuild import bundle, footer
from bench.graph import expected, tracked, verify_graph
from bench.paired import protocol, scope
from bench.receipts import notice
from bench.whole import PIN, STATEMENTS, TARGET, plan
from proofspeed_cli.check import FOUNDATIONS
from proofspeed_cli.inspect import replay_tree
from proofspeed_cli.package import rollback
from proofspeed_cli.project import module_path, pins
from proofspeed_cli.run import digest, save, sha

FILES = {"lean-toolchain", "lake-manifest.json", "lakefile.toml", "LICENSE", "NOTICE", "UPSTREAM.txt",
         "ATTRIBUTION.md", "README.md", "proofspeed/original.txt", "proofspeed/change.diff",
         "proofspeed/state.json", "proofspeed/Check.lean", "proofspeed/declarations.json"}
STABLE = ("name", "kind", "universes", "type_hash", "kernel_replayed", "private", "internal")


def path(name):
    return module_path(name).with_suffix(".lean").as_posix()


def client():
    return "import Main\n" + "".join(
        f"example : {goal} := {name}\n#print axioms {name}\n" for name, goal in STATEMENTS.items())


def combine(left, right, changes):
    """Use actual structural comparison results for the change bits.

    Lean hashes are convenience labels. They never establish equality.
    Repeated names in different modules have separate records.
    """
    need(left.keys() == right.keys() and changes.keys() <= right.keys(), "incomplete declaration tables")
    result = {}
    for module in sorted(left):
        a, b = ({r["name"]: r for r in obj[module]} for obj in (left, right))
        need(len(a) == len(left[module]) and len(b) == len(right[module]) and a.keys() == b.keys(),
             f"unmatched declarations in {module}")
        changed = set(changes.get(module, {}).get("changed", []))
        need(changed <= b.keys(), "unknown changed declaration")
        records = []
        for name in sorted(b):
            old, new = a[name], b[name]
            need(all(old[k] == new[k] for k in STABLE), f"identity changed in {module}.{name}")
            if new["kernel_replayed"]:
                need(set(new["axioms"]) <= set(old["axioms"]) <= set(FOUNDATIONS),
                     f"additional axiom for {module}.{name}")
            else:
                need(old["axioms"] is None and new["axioms"] is None, "runtime value has axioms")
            if name in changed:
                need(new["kind"] == "theorem" and new["kernel_replayed"], "unexpected body change")
            else:
                need(old["value_hash"] == new["value_hash"], f"unreported body change in {module}.{name}")
            records.append({**new, "changed": name in changed, "original_axioms": old["axioms"],
                            "original_value_hash": old["value_hash"], "original_value_nodes": old["value_nodes"]})
        result[module] = records
    return result


def counts(rows):
    entries = [r for batch in rows.values() for r in batch]
    proofs = [r for r in entries if r["kind"] == "theorem"]
    return {"modules": len(rows), "declarations": len(entries), "theorems": len(proofs),
            "changed": sum(r["changed"] for r in entries),
            "replayed": sum(r["kernel_replayed"] for r in entries),
            "axioms_removed": sum(r["axioms"] != r["original_axioms"] for r in entries),
            "original_theorem_nodes": sum(r["original_value_nodes"] for r in proofs),
            "theorem_nodes": sum(r["value_nodes"] for r in proofs),
            "original_value_nodes": sum(r["original_value_nodes"] for r in entries),
            "value_nodes": sum(r["value_nodes"] for r in entries)}


def credit(edition):
    return (f"Upstream GRH source for the {edition} edition\n"
            f"https://github.com/lsernau/grh-lean/tree/{PIN['rev']}/{edition}\n"
            "The original proof is Levent Alpöge’s, with Claude.\n"
            "Copyright 2026 Anthropic, PBC. See LICENSE, NOTICE and ATTRIBUTION.md.\n"
            f"ProofSpeed changed four pullback proofs in {path(TARGET[edition])}.\n"
            "See proofspeed/change.diff for the edits and proofspeed/original.txt for the original file.\n"
            "The Lake source root was moved and the challenge template omitted.\n")


def readme(edition, module):
    kind = "readable" if edition == "grh" else "compact"
    return f"""# ProofSpeed · GRH {kind} edition

This is the complete local import graph of `Main`, from the
[pinned {kind} edition](https://github.com/lsernau/grh-lean/tree/{PIN['rev']}/{edition}).
The original proof is Levent Alpöge's, with Claude. The upstream project
credits Claude with the Lean text. Copyright 2026 Anthropic, PBC.
See LICENSE, NOTICE and ATTRIBUTION.md for the original terms and credits.

ProofSpeed rewrote four pullback proofs in `{module}`. It moved the
source modules to the package root, retained the Lean and Mathlib pins,
and omitted the separate challenge template and its Lake target.
The package contains no build cache. Use one GRH edition at a time.

## Rebuild and check

Use Lean 4.35.0, the exact release in lean-toolchain. Allow substantial
time, memory and free disk space for Mathlib and the checking processes.

```sh
lake exe cache get
lake build
lake env lean proofspeed/Check.lean
```

Use this package as a local Lake dependency named `GRH` and write
`import Main` to access the five public results. The consumer in
`proofspeed/Check.lean` checks their types and prints their axioms.

## Inspect or restore

`proofspeed/declarations.json` groups entries by module. Each entry
records its original and emitted axiom dependencies, value sizes, changed
proof status, level parameters and type hash. Hashes are lookup aids.
The structural checks compare actual Lean expressions. Runtime-only
entries have no mathematical axiom claim. The [verification guide](https://github.com/nazeeh111/ProofSpeed/blob/v0.1.0/docs/contract.md)
explains the scope. See the [complete build results](https://github.com/nazeeh111/ProofSpeed/blob/v0.1.0/docs/projects.md)
for measurements of the fixed builds.

Read `proofspeed/change.diff` to see the source edits. To undo them on a
copy of this package, run `bin/proofspeed rollback /path/to/copy` from a
ProofSpeed checkout, then rebuild the copy. The backup restores the exact
original Lean file. The map and diff still describe the distributed version.
"""


def write_sources(before, after, home, edition, recipe, declarations):
    files, _, _ = plan(edition)
    target = TARGET[edition]
    changed = expected(edition, recipe)
    home.mkdir(parents=True, exist_ok=False)
    for module, source in files.items():
        rel = path(module)
        original, measured = (root / "src" / rel for root in (before, after))
        need(not original.is_symlink() and not measured.is_symlink() and
             sha(original) == source["sha256"] and sha(measured) == changed[module], "source mismatch")
        dest = home / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(measured.read_bytes() + (footer(recipe) if module == target else b""))
    for name in ("LICENSE", "NOTICE", "ATTRIBUTION.md", "lean-toolchain", "lake-manifest.json"):
        src = before / name
        need(src.is_file() and not src.is_symlink(), "missing upstream attribution or pins")
        shutil.copyfile(src, home / name)
    config = (before / "lakefile.toml").read_text()
    pre, marker, end = config.partition('[[lean_lib]]\nname = "Challenge"')
    need(marker and end.strip() == 'srcDir = ".."' and pre.count('srcDir = "src"\n') == 1,
         "unexpected upstream library layout")
    config = '# ProofSpeed moved sources to the root and removed the challenge template.\n' + pre
    (home / "lakefile.toml").write_text(config.replace('srcDir = "src"\n', '').rstrip() + "\n")
    version, lake = pins(home)
    need(version == PIN["lean"] and lake["name"] == "GRH" and
         lake["defaultTargets"] == ["Lib", "New", "Main"], "changed Lake targets")
    (home / "README.md").write_text(readme(edition, target))
    (home / "UPSTREAM.txt").write_text(credit(edition))
    meta = home / "proofspeed"
    meta.mkdir()
    rel = path(target)
    old, new = before / "src" / rel, home / rel
    (meta / "original.txt").write_bytes(old.read_bytes())
    (meta / "change.diff").write_text("".join(difflib.unified_diff(
        old.read_text().splitlines(True), new.read_text().splitlines(True), "a/" + rel, "b/" + rel)))
    save(meta / "state.json", {"schema": 1, "module": target, "file": rel,
                                "original": sha(old), "emitted": sha(new)})
    save(meta / "declarations.json", declarations)
    (meta / "Check.lean").write_text(client())


def validate(record, before, after):
    spec = protocol(before, after)
    name = spec["edition"] + "-full.tar.gz"
    need(record["protocol"] == spec and record["recipe"] == spec["recipe"] == spec["edition"] + "-lift"
         and record["edition"] == spec["edition"] and record["build_run"] == spec["rewrite"]["run"],
         "wrong complete library")
    need(record["actual_interfaces_sha256"] == record_hash(after["interfaces"]["interfaces"]),
         "archive inventory differs from observed structural changes")
    info = record["library"]
    graph = after["graph"]["tree"]
    counts = info["counts"]
    changes = after["interfaces"]["interfaces"]["changes"]
    need(info["archive"] == name and info["bytes"] > 0 and info["rolled_back"] and
         counts["modules"] == len(graph["modules"]) and counts["declarations"] == graph["count"] and
         counts["replayed"] == graph["replayed"] and
         counts["changed"] == sum(len(v["changed"]) for v in changes.values()),
         "incomplete project package")
    need(info["target_sha256"] == registered()[spec["recipe"] + ".tar.gz"]["source_sha256"] and
         info["client_sha256"] == after["build"]["main"]["source_sha256"], "wrong target or client")
    for side, base in [("original", before), ("rewrite", after)]:
        check = info["indexed"][side]
        need(check["process"]["exit_code"] == 0 and check["process"]["peak_rss_bytes"] > 0
             and check["kernel_ns"] > 0 and check["scope_sha256"] == scope(base["graph"]["tree"]),
             "incomplete indexed replay")


def run(out, record, targets, before, after):
    edition, recipe = record["edition"], record["recipe"]
    need(recipe == edition + "-lift" and recipe + ".tar.gz" in registered(), "unreleased transformation")
    inputs, receipts = {}, {}
    for label, target in targets.items():
        row = replay_tree(target, tracked(edition), declarations=True)
        row.update(edition=edition, upstream=PIN["rev"], recipe="original" if label == "original" else recipe)
        tree = row["tree"]
        inputs[label] = tree.pop("declarations")
        index_ns = tree.pop("index_ns")
        verify_graph(row)
        need(scope(tree) == record["protocol"][label]["scope_sha256"], "scope drift")
        receipts[label] = {"process": row["process"], "scope_sha256": scope(tree),
                           "index_ns": index_ns, "kernel_ns": tree["kernel_ns"]}
        print("Indexed", label, tree["count"], "local declarations", flush=True)
    entries = combine(inputs["original"], inputs["rewrite"], after["interfaces"]["interfaces"]["changes"])
    home = out / "ProofSpeed"
    write_sources(targets["original"].path, targets["rewrite"].path, home, edition, recipe, entries)
    archive = out / (edition + "-full.tar.gz")
    bundle(home, archive)
    info = {"archive": archive.name, "bytes": archive.stat().st_size, "archive_sha256": sha(archive),
            "target_sha256": sha(home / path(TARGET[edition])), "client_sha256": sha(home / "proofspeed/Check.lean"),
            "map_sha256": sha(home / "proofspeed/declarations.json"), "indexed": receipts,
            "counts": counts(entries)}
    info["rolled_back"] = rollback(home) and not rollback(home)
    record["library"] = info
    validate(record, before, after)
    verify_archive(archive, record)
    save(out / "library.json", record)
    notice("library", {"digest": record_hash(record), "record": record})


def verify_archive(archive: Path, record):
    info, ed = record["library"], record["edition"]
    need(sha(archive) == info["archive_sha256"] and archive.stat().st_size == info["bytes"],
         "complete archive digest mismatch")
    listing = plan(ed)[0]
    with tarfile.open(archive, "r:gz") as tar:
        content = {}
        for item in tar:
            need(item.isfile() and item.name.startswith("ProofSpeed/") and item.name not in content,
                 "unexpected archive entry")
            content[item.name] = tar.extractfile(item).read()
    files = {name.removeprefix("ProofSpeed/"): data for name, data in content.items()}
    need(set(files) == FILES | {path(n) for n in listing}, "unexpected library contents")
    for n, item in listing.items():
        source = files[path(n)]
        want = info["target_sha256"] if n == TARGET[ed] else item["sha256"]
        need(digest(source) == want, "different source in complete package")
    index = files["proofspeed/declarations.json"]
    need(digest(index) == info["map_sha256"] and counts(json.loads(index)) == info["counts"],
         "invalid complete declaration map")
    need(files["UPSTREAM.txt"] == credit(ed).encode() and files["proofspeed/change.diff"] and
         files["proofspeed/Check.lean"] == client().encode() and
         digest(files["proofspeed/original.txt"]) == listing[TARGET[ed]]["sha256"] and
         files["lean-toolchain"].decode().strip() == "leanprover/lean4:v" + PIN["lean"] and
         tomllib.loads(files["lakefile.toml"].decode())["require"][0]["rev"] == PIN["mathlib"],
         "invalid consumer, backup or toolchain")
