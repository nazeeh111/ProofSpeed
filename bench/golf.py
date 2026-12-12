"""Run the public GRH layout tools on every held-out proof, without changing names.

Preparation uses their pinned 4.35 Mathlib parser. Each result is then
compiled in the exact 4.36 project of the original and checked independently.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.cases import CASES, COHORT, HERE, prepare
from bench.fetch import checkout
from proofspeed_cli.run import read, save, sha

TOOL = {"url": "https://github.com/user8485720/grh-golf-entry.git",
        "rev": "18efe4cdfb90f3a4d895aca766377f3c61f831dc"}
FILES = ["leaderboard_count.py", "join_tactics.py", "pack_commands.py", "squeeze_ws.py",
         "parse_check.py", "ParseCmp.lean"]


def inputs(work, tools, cases):
    path = work / "input/Lib"
    path.mkdir(parents=True, exist_ok=False)
    spec = importlib.util.spec_from_file_location("counter", tools / "leaderboard_count.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for case in cases:
        root, src = prepare(case, work / case)
        original = (src / CASES[case]["source"]).read_text()
        (path / f"{case}.lean").write_text(module.strip_comments(original))
    return path.parent


def layout(work, destination, lean, packages, cases):
    checkout(work / "golf", TOOL["url"], TOOL["rev"])
    tools = work / "golf/tools"
    src = inputs(work, tools, cases)
    arguments = ["--lean", lean, "--packages", packages, "--jobs", "1"]
    def run(script, *args, codes=(0,)):
        status = subprocess.run([sys.executable, "-I", tools / script, *args], cwd=work)
        if status.returncode not in codes:
            raise RuntimeError(f"{script} exited {status.returncode}")
    def parse(tree, tag):
        report = work / (tag + ".json")
        run("parse_check.py", src, tree, *arguments, "--normalised", "--report", report,
            "--work", work / tag, codes=(0, 1))
        return read(report)["different"]
    joined, packed, alternate, final = [work / k for k in ("joined", "packed", "slow", "final")]
    run("join_tactics.py", src, joined, *arguments, "--work", work / "join")
    run("pack_commands.py", joined, packed, "--join-imports", "--append-ambiguous", "--append-to-imports")
    run("pack_commands.py", joined, alternate, "--join-imports")
    changed = parse(packed, "pack-check")
    for rel in changed:
        if rel not in {f"Lib/{k}.lean" for k in cases}:
            raise ValueError("unexpected tool path")
        shutil.copyfile(alternate / rel, packed / rel)
    run("squeeze_ws.py", packed, final, *arguments, "--lambda", "--work", work / "squeeze")
    failed = parse(final, "final-check")
    destination.mkdir(parents=True, exist_ok=False)
    for case in cases:
        file = f"Lib/{case}.lean"
        result = destination / (case + ".lean")
        shutil.copyfile(final / file, result)
        info = {"pin": TOOL, "original": CASES[case]["sha256"], "candidate": sha(result),
                "size": result.stat().st_size, "lines": len(result.read_bytes().splitlines()),
                "pack": "conservative" if file in changed else "aggressive",
                "normalized_parse": file not in failed, "lean_parser": "4.35.0"}
        print(case, info, flush=True)
        save(destination / (case + ".json"), info)


def hosted(folder, cases):
    folder.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        stage = Path(temp)
        home = stage / "lean"
        subprocess.run([HERE / "toolchain.sh", "4.35.0", home], check=True)
        env = dict(os.environ, PATH=str(home / "bin") + os.pathsep + os.environ["PATH"])
        project = stage / "upstream/grh"
        # The same manifest, checked out via the standard, pinned fetcher.
        subprocess.run([sys.executable, HERE / "fetch.py", "grh", project.parent, "--lean", "4.35.0"],
                       env=env, check=True)
        subprocess.run(["lake", "exe", "cache", "get"], cwd=project, env=env, check=True)
        layout(stage, folder / "candidates", home / "bin/lean", project / ".lake/packages", cases)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("out", type=Path)
    cli.add_argument("--lean", type=Path, help="existing Lean 4.35 binary")
    cli.add_argument("--packages", type=Path, help="pinned GRH .lake/packages with Mathlib cache")
    cli.add_argument("--follow-up", action="store_true", help="process the separate large-file comparison")
    args = cli.parse_args()
    cases = COHORT["follow_up" if args.follow_up else "held_out"]
    try:
        if args.lean and args.packages:
            target = args.out.resolve()
            target.mkdir(parents=True, exist_ok=False)
            with tempfile.TemporaryDirectory(dir=target, ignore_cleanup_errors=True) as td:
                layout(Path(td), target / "candidates", args.lean.resolve(), args.packages.resolve(), cases)
        elif args.lean or args.packages:
            cli.error("supply both --lean and --packages")
        else:
            hosted(args.out.resolve(), cases)
    except Exception as exc:
        print("::error title=Compaction::" + str(exc)[-950:].replace("%", "%25").replace("\n", "%0A"))
        raise
