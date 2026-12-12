"""Checkpointed build of the local GRH graph, with an optional measured source substitution.

The dependency-independent prefix can be reused by either edition of one
module. We always build the actual Main consumer. Graph reachability alone
never counts as a successful build.
"""
from __future__ import annotations

import argparse
from functools import lru_cache
from graphlib import TopologicalSorter
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from types import MappingProxyType

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.cases import ROOT
from bench.compare import announce
from bench.corpus import clean
from bench.evidence import need
from bench.geometry.rebuild import recipe
from bench.grh import PIN, diagnostic
from proofspeed_cli.check import FOUNDATIONS, lean4lean_count, tools
from proofspeed_cli.project import Project, module_path
from proofspeed_cli.run import Rejected, measure, read, save, sha

TARGET = {"grh": "Lib.General.Geometry.LineBundles",
          "grh-compact": "Lib.General.Geometry.ProjectiveSpace"}
STATEMENTS = {
    "riemannHypothesis": "RiemannHypothesis",
    "riemannZeta_eq_zero_re": "RiemannZetaZerosOnLine",
    "LFunction_ne_zero_of_half_lt_re": "DirichletLNonvanishingRightOfHalf",
    "LFunction_eq_zero_re": "DirichletLZerosOnLine",
    "LFunction_eq_zero_re_of_isPrimitive": "PrimitiveDirichletLZerosOnLine",
}


def plan(edition):
    # Joining many receipts visits the same graph repeatedly. Key the
    # partition by the full input bytes so an edited inventory is never
    # hidden by an old timestamp, length or a process-local path cache.
    return _plan(edition, (ROOT / "results/grh/sources.json").read_bytes())


@lru_cache(maxsize=2)
def _plan(edition, raw):
    inventory = json.loads(raw)
    need(inventory["revision"] == PIN["rev"], "inventory mismatch")
    modules = inventory["editions"][edition]["modules"]
    graph = {m: set(v["imports"]) & modules.keys() for m, v in modules.items()}
    order = list(TopologicalSorter({m: sorted(deps) for m, deps in graph.items()}).static_order())
    affected = {TARGET[edition]}
    for name in order:
        if graph[name] & affected:
            affected.add(name)
    need("Main" in affected and "Challenge" not in modules, "unexpected GRH root graph")
    frozen = {name: MappingProxyType({**v, "imports": tuple(v["imports"]),
                                     "tokens": MappingProxyType(v["tokens"])})
              for name, v in modules.items()}
    return (MappingProxyType(frozen), tuple(n for n in order if n not in affected),
            tuple(n for n in order if n in affected))


def signatures(project):
    main = project / "src/Main.lean"
    defs = project / "src/Statements.lean"
    text = clean(main.read_text())
    goals = dict(re.findall(r"(?m)^theorem\s+(\w+)\s*:\s*(\w+)\s*:=", text))
    need(goals == STATEMENTS and list(goals) == PIN["roots"], "unexpected root types")
    need(not re.search(r"\b(?:admit|sorry|native_decide|sorryAx)\b", text), "inadmissible root")
    need(sha(defs) == "79ef7ca776e42abe1f46caee13ea09bd19f1e2d0b1620d8d5d200258f33b47bf",
         "changed named propositions")
    return {"theorems": goals, "statements_sha256": sha(defs), "main_sha256": sha(main)}


def use_recipe(project, name):
    if name in ["base", "original"]:
        return None
    file, doc, _, _ = recipe(name)
    screen = doc["data"]["screen"]
    need(screen["module"] == TARGET[project.name] and screen["edition"] == project.name, "wrong target")
    patch = ROOT / "bench/geometry" / (name + ".diff")
    subprocess.run(["git", "apply", "--check", patch], cwd=project.parent, check=True)
    subprocess.run(["git", "apply", patch], cwd=project.parent, check=True)
    source = project / "src" / module_path(screen["module"]).with_suffix(".lean")
    need(sha(source) == doc["data"]["decision"]["output_sha256"], "patch differs from measured bytes")
    return {"module": screen["module"], "source_sha256": sha(source), "receipt_sha256": sha(file)}


def import_main(project, out):
    p = Project(project, "Main", 1800)
    f = out / "Client.lean"
    f.write_text("import Main\n" + "".join(
        f"example : {goal} := {name}\n#print axioms {name}\n" for name, goal in STATEMENTS.items()))
    log, cost = p.run("import-main", [p.bin / "lean", "-j1", f])
    deps = {}
    for name in STATEMENTS:
        hit = re.search(r"'" + re.escape(name) + r"' depends on axioms: \[([^]]*)\]", log)
        if hit:
            deps[name] = sorted(x.strip() for x in hit[1].split(","))
        elif f"'{name}' does not depend on any axioms" in log:
            deps[name] = []
        else:
            raise ValueError("missing axiom statement " + name)
        need(set(deps[name]) <= set(FOUNDATIONS), "unsupported transitive axiom")
    kernel, process = p.json("main-replay", [p.probe, "replay", p.cached_olean])
    other = tools(p, ["lean4lean"])["lean4lean"]
    log, charge = p.run("lean4lean", [other, "Main"])
    count = lean4lean_count(log, kernel)
    need(count >= len(STATEMENTS), "incomplete Main replay")
    return {"consumer": cost, "source_sha256": sha(f), "axioms": deps,
            "lean": {**process, **kernel}, "lean4lean": {**charge, "declarations": count, "sha256": sha(other)}}


def run(project, out, case, resume=None, budget=275, *, keep=False, replay=False, kernel=None,
        reference=None, graph=None, pairs=None, effects=None, library=None, exports=None, checker_pairs=None,
        definitions=False, distribution=None):
    need(project.name in TARGET, "unknown project")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=project, text=True).strip()
    need(head == PIN["rev"], "wrong source revision")
    modules, base, dependents = plan(project.name)
    out.mkdir(parents=True, exist_ok=True)
    for name in modules:
        need(sha(project / "src" / module_path(name).with_suffix(".lean")) == modules[name]["sha256"],
             f"unexpected input bytes for {name}")
    contract = signatures(project)
    transform = use_recipe(project, case)
    order = base if case == "base" else base + dependents
    current = {"edition": project.name, "upstream": head, "recipe": case,
               "target": TARGET[project.name], "total": len(modules), "base": len(base),
               "downstream_including_target": len(dependents), "transformation": transform,
               "contract": contract, "source_run": os.environ.get("GITHUB_RUN_ID"),
               "commit": os.environ.get("GITHUB_SHA"), "batches": [], "complete": False}
    objects = project / ".lake/build/lib/lean"
    start = time.monotonic()
    if resume:
        resume = resume.resolve()
        state = read(resume / "state.json")
        need(state["edition"] == project.name and state["upstream"] == head and
             state["recipe"] in ("base", case) and state["contract"] == contract,
             "unrelated checkpoint")
        need(state["recipe"] == "base" or state["transformation"] == transform, "changed recipe")
        cache = resume / "objects.tar.zst"
        need(sha(cache) == state["objects_sha256"], "corrupt build cache")
        subprocess.run(["tar", "--zstd", "-xf", cache], cwd=project, check=True)
        current["previous_run"] = state["source_run"]
        current["resumed"] = state["built"]
    def built():
        return [name for name in order if (objects / module_path(name).with_suffix(".olean")).is_file()]
    existing = set(built())
    if resume:
        need(len(existing) == current["resumed"], "incomplete checkpoint")
    if replay or kernel or reference or pairs or effects or library or exports or checker_pairs or definitions or distribution:
        need(resume and case != "base" and state["recipe"] == case and state["complete"]
             and len(existing) == len(modules), "a complete matching graph is required for replay")
        if pairs or effects or library or exports or checker_pairs:
            from bench.paired import run as compare_times
            compare_times(project, out, state, sha(resume / "state.json"),
                          (pairs or effects or library or exports or checker_pairs).resolve(), effects=bool(effects),
                          library=bool(library), exports=bool(exports), checker_pairs=bool(checker_pairs))
        elif distribution:
            from bench.distribution import run as check_distribution
            check_distribution(project, out, state, sha(resume / "state.json"), distribution.resolve())
        elif definitions:
            from bench.definitions import run as measure_definitions
            measure_definitions(project, out, state, sha(resume / "state.json"))
        elif reference:
            from bench.interfaces import run as compare_builds
            compare_builds(project, out, state, sha(resume / "state.json"), reference.resolve())
        elif kernel:
            from bench.kernels import check
            check(project, out, state, sha(resume / "state.json"), kernel, graph=graph)
        else:
            from bench.graph import measure_graph
            measure_graph(project, out, state, sha(resume / "state.json"))
        return
    missing = [n for n in order if n not in existing]
    print(project.name, "building", len(missing), "modules", flush=True)
    deadline = start + budget * 60
    for pos in range(0, len(missing), 32):
        if time.monotonic() > deadline - 120:
            break
        chunk = missing[pos:pos+32]
        try:
            _, cost = measure("build", ["lake", "build", *["+" + n for n in chunk]],
                              project, dict(os.environ), timeout=max(60, int(deadline - time.monotonic())))
        except Rejected as exc:
            if "timeout after" not in str(exc):
                raise
            current["interrupted_batch"] = exc.metrics
            break
        count = len(built())
        current["batches"].append({"built": count, "targets": chunk, "process": cost})
        current["built"] = count
        save(out / "state.json", current)
        print("Built", count, "of", len(order), "local modules", flush=True)
    current["built"] = len(built())
    current["complete"] = current["built"] == len(order)
    if current["complete"] and case != "base":
        current["main"] = import_main(project, out)
    if keep or case == "base" or not current["complete"]:
        # Only public compiled objects from this pinned project. Never include
        # the checkout, credentials, git history, dependencies or runner logs.
        cache = out / "objects.tar.zst"
        paths = [name for name in [".lake/build/lib/lean", ".lake/build/ir"] if (project / name).is_dir()]
        need(paths and current["built"] > 0, "no checkpointable build")
        for directory in paths:
            for item in (project / directory).rglob("*"):
                need(not item.is_symlink() and not item.name.startswith(".env"), "nonportable cache entry")
        subprocess.run(["tar", "-I", "zstd -T2 -4", "-cf", cache, *paths], cwd=project, check=True)
        current.update(objects_sha256=sha(cache), objects_bytes=cache.stat().st_size)
    current["wall_seconds"] = round(time.monotonic() - start, 2)
    save(out / "state.json", current)
    summary = {k: v for k, v in current.items() if k != "batches"}
    summary["state_sha256"] = sha(out / "state.json")
    announce("downstream", summary)


def local_copy(project, temp):
    """Isolate source substitutions and local Lake outputs, retaining the external cache."""
    need(project.name in TARGET and (project / ".lake/packages").is_dir(), "prepare the pinned edition first")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=project, text=True).strip()
    need(head == PIN["rev"], "wrong source revision")
    root = temp / "source"
    subprocess.run(["git", "clone", "--quiet", "--no-hardlinks", "--no-checkout", project.parent, root],
                   check=True)
    subprocess.run(["git", "checkout", "--quiet", "--detach", head], cwd=root, check=True)
    target = root / project.name
    (target / ".lake").mkdir()
    (target / ".lake/packages").symlink_to(project / ".lake/packages", target_is_directory=True)
    return target


def launch(args):
    source, out = args.project.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    need(not any(out.iterdir()), "use a new output directory and --resume to read an old checkpoint")
    need(not args.graph or args.kernel in ("lean4lean", "lean4lean-files", "lean4lean-scan"), "--graph accompanies --kernel lean4lean")
    with tempfile.TemporaryDirectory(dir=out, ignore_cleanup_errors=True) as tmp:
        project = source if args.disposable else local_copy(source, Path(tmp))
        run(project, out, args.case, args.resume, keep=args.keep, replay=args.replay,
            kernel=args.kernel, reference=args.reference, graph=args.graph, pairs=args.pairs,
            effects=args.effects, library=args.library, exports=args.exports, checker_pairs=args.checker_pairs,
            definitions=args.definitions, distribution=args.distribution)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("project", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("case")
    cli.add_argument("--resume", type=Path)
    cli.add_argument("--graph", type=Path, help="local replay graph.json for checking Lean4Lean coverage")
    cli.add_argument("--disposable", action="store_true",
                     help="runner-only option to build and apply the edit inside a disposable clone")
    cli.add_argument("--keep", action="store_true", help="save a whole build for fresh replay")
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument("--distribution", type=Path, help="verify an extracted full source map against the original")
    modes.add_argument("--definitions", action="store_true", help="recheck tiltTheory on an original checkpoint")
    modes.add_argument("--replay", action="store_true", help="time a completed graph from --resume")
    modes.add_argument("--kernel", choices=["nanoda", "lean4lean", "lean4lean-files", "lean4lean-scan"], help="independent graph check")
    modes.add_argument("--reference", type=Path, help="compare all interfaces with an original build")
    modes.add_argument("--pairs", type=Path, help="alternate fresh graph replays with an original build")
    modes.add_argument("--effects", type=Path, help="diagnose changed proof bodies with an original build")
    modes.add_argument("--library", type=Path, help="assemble full source and axiom map with an original build")
    modes.add_argument("--exports", type=Path, help="compare complete five-root exports on the same host")
    modes.add_argument("--checker-pairs", type=Path, help="pair fresh Lean4Lean checks on every module")
    args = cli.parse_args()
    try:
        launch(args)
    except Exception as exc:
        diagnostic("downstream", exc)
        raise
