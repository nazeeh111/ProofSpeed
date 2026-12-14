from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .compiler import build_package, explain, profile
from .inspect import comparison_text, explanations, measure_original, measurements_text, replay_tree, survey
from .package import rollback
from .project import Project, path_entry
from .verify import verify
from .tree import verify_tree
from .run import Rejected, read, report_target, write_report


def positive(s):
    n = int(s)
    if n < 1:
        raise argparse.ArgumentTypeError("must be positive")
    return n


def parser():
    cli = argparse.ArgumentParser(prog="proofspeed", description="Profile, rewrite and independently recheck Lean proofs.")
    cli.add_argument("--version", action="version", version=__version__)
    sub = cli.add_subparsers(dest="command", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("project", type=Path, help="pinned Lake project with lakefile.toml")
    common.add_argument("module", help="dotted Lean module name")
    common.add_argument("--work", type=Path, help="private run and checkpoint directory")
    common.add_argument("--timeout", type=positive, default=1800, help="per-process seconds")
    p = sub.add_parser("profile", parents=[common], help="report source locations and kernel unfoldings")
    p.add_argument("--json", type=Path)
    p.add_argument("--fresh", action="store_true")
    p.add_argument("--definitions", action="store_true", help="also recheck safe definition bodies for unfold counts")
    p.add_argument("--top", type=positive, default=8)
    p.add_argument("--engine", action="append", choices=["nanoda", "lean4lean", "leanchecker"],
                   help="also time fresh replay, export and this checker (repeatable)")
    p.add_argument("--repeat", type=positive, default=3, help="fresh process rounds with --engine")
    s = sub.add_parser("survey", parents=[common], help="profile all local imports and write a resumable index")
    s.add_argument("--json", type=Path, help="index path (default WORK/survey.json)")
    s.add_argument("--fresh", action="store_true")
    t = sub.add_parser("replay-tree", parents=[common], help="replay the entire local import graph in one process")
    t.add_argument("--json", type=Path, help="save per-module kernel costs and source digests")
    t.add_argument("--top", type=positive, default=8)
    t.add_argument("--declarations", action="store_true",
                   help="include all local declaration identities, sizes and transitive axioms in --json")
    t.add_argument("--trace", action="append", default=[],
                   help="list public root theorems whose closure uses this local declaration")
    e = sub.add_parser("explain", help="inspect a profile or compiler report without rebuilding")
    e.add_argument("report", type=Path)
    e.add_argument("--name", help="one declaration and its generated theorem helpers")
    e.add_argument("--top", type=positive, default=5)
    side = e.add_mutually_exclusive_group()
    side.add_argument("--candidate", action="store_true", help="inspect just the candidate")
    side.add_argument("--compare", action="store_true",
                      help="pair --name and its helpers in a recorded accepted report")
    e.add_argument("--candidate-source", type=Path,
                   help="candidate file to pair with --source in a comparison")
    e.add_argument("--source", type=Path, help="show excerpts from this exact measured source")
    c = sub.add_parser("compile", parents=[common], help="write a separate checked Lake package")
    c.add_argument("-o", "--out", required=True, type=Path)
    c.add_argument("--check", type=Path, help="additional Lean consumer statements to check after importing the module")
    c.add_argument("--engine", action="append", choices=["nanoda", "lean4lean", "leanchecker"],
                   help="repeat to require multiple checkers (default nanoda and leanchecker)")
    c.add_argument("--repeat", type=positive, default=3,
                   help="fresh process pairs (default 3, fewer than 3 can only emit the original)")
    c.add_argument("--hints", type=Path, help="trusted JSON map of theorem names to candidate Lean proof terms")
    c.add_argument("--only", action="append", help="target a fully qualified theorem name")
    c.add_argument("--pass", dest="passes", action="append", choices=["share", "symmetry", "lemma", "decide", "certificate", "ext", "lift"])
    c.add_argument("--require-change", action="store_true", help="exit 2 on a safe fallback")
    v = sub.add_parser("verify", parents=[common], help="rebuild a package against a trusted original")
    v.add_argument("package", type=Path)
    v.add_argument("--check", type=Path, help="additional consumer statements under the target import")
    v.add_argument("--engine", action="append", choices=["nanoda", "lean4lean", "leanchecker"])
    v.add_argument("--json", type=Path)
    v.add_argument("--export", type=Path, help="write the checked theorem closure to a new .ndjson or .gz file")
    u = sub.add_parser("verify-tree", parents=[common], help="compare and recheck two complete local import graphs")
    u.add_argument("package", type=Path, help="separately built candidate project")
    u.add_argument("--map", type=Path, help="compare a supplied complete declaration map against the recomputed map")
    u.add_argument("--check", type=Path, help="same additional consumer statements to check on both sides")
    u.add_argument("--engine", action="append", choices=["nanoda", "lean4lean", "leanchecker"])
    u.add_argument("--json", type=Path, help="write coverage, declaration map and kernel receipts")
    u.add_argument("--export", type=Path, help="preserve the checked theorem closure")
    r = sub.add_parser("rollback", help="restore the original proof file in an emitted package")
    r.add_argument("package", type=Path)
    return cli


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "explain":
            report = read(args.report)
            try:
                if args.compare:
                    text = comparison_text(report, name=args.name, source=args.source,
                                           candidate_source=args.candidate_source)
                else:
                    if args.candidate_source:
                        raise Rejected("usage", "--candidate-source requires --compare")
                    text = explanations(report, name=args.name, top=args.top,
                                        part="candidate" if args.candidate else "original", source=args.source)
            except (AttributeError, IndexError, TypeError, KeyError) as exc:
                raise Rejected("explain", f"incomplete or invalid report ({exc})") from exc
            print(text)
            return 0
        if args.command == "rollback":
            print("Restored original" if rollback(args.package) else "Already original")
            return 0
        if args.command == "replay-tree" and args.declarations and not args.json:
            raise Rejected("usage", "--declarations requires a --json output path")
        work = (args.work or args.project / ".proofspeed").resolve()
        path_entry(work)
        if args.command in {"survey", "profile", "verify", "replay-tree", "verify-tree"}:
            target = args.json or (work / "survey.json" if args.command == "survey" else None)
            if target:
                report_target(target, args.command)
        if args.command == "verify-tree":
            if args.map and args.json and args.map.resolve() == args.json.resolve():
                raise Rejected("output", "use separate paths for the input map and the JSON report")
            if args.export and (args.export.is_symlink() or args.export.exists() or
                                args.json and args.export.resolve() == args.json.resolve()):
                raise Rejected("output", "use a new, separate export destination")
        project = Project(args.project, args.module, args.timeout)
        if args.command == "replay-tree":
            report = replay_tree(project, args.trace, declarations=args.declarations)
            if args.json:
                write_report(args.json, args.command, report)
            tree, proc = report["tree"], report["process"]
            modules = len(tree['modules'])
            print(f"{modules} local module{'s' if modules != 1 else ''}  {tree['replayed']:,} replayed constants  "
                  f"{tree['kernel_ns']/1e9:.3f} s kernel  {proc['wall_ns']/1e9:.3f} s process  "
                  f"{proc['peak_rss_bytes'] / 2**20:.1f} MiB peak RSS")
            for row in sorted(tree["modules"], key=lambda r: -r["kernel_ns"])[:args.top]:
                print(f"  {row['kernel_ns']/1e6:10.3f} ms  {row['module']}")
            print("Axioms  " + (", ".join(tree["axioms"]) or "none"))
            for name, users in sorted(tree["used_by"].items()):
                print(f"{name}  " + (", ".join(users) or "no public theorem in the root uses it"))
            return 0
        if args.command == "survey":
            report = survey(project, work, target, fresh=args.fresh)
            print(f"Index written to {target}")
            return 0 if report["complete"] else 1
        if args.command == "verify-tree":
            data = verify_tree(project, args.package, work, args.engine or ["nanoda"],
                               args.check, args.export, args.map)
            if args.json:
                write_report(args.json, args.command, data)
            info = data["counts"]
            print(f"Verified {info['modules']} local modules, {info['declarations']:,} entries, "
                  f"{info['changed']} changed proofs and {len(data['axioms'])} public theorem roots")
            for name, axioms in data["axioms"].items():
                print(f"  {name}  " + (", ".join(axioms) or "axiom-free"))
            return 0
        if args.command == "verify":
            if args.export and args.json and args.export.resolve() == args.json.resolve():
                raise Rejected("output", "use separate paths for the export and the JSON report")
            data = verify(project, args.package, work, args.engine or ["nanoda", "leanchecker"],
                          args.check, args.export)
            if args.json:
                write_report(args.json, args.command, data)
            print(f"Verified {args.module} with {len(data['axioms'])} public theorem roots")
            for name, axioms in data["axioms"].items():
                print(f"  {name}  {', '.join(axioms) or 'axiom-free'}")
            return 0
        if args.command == "profile":
            data, hit = profile(project, work, fresh=args.fresh, definitions=args.definitions)
            p = data["profile"]
            print(f"{project.module}  {p['count']} declarations  {p['closure_count']:,} in closure"
                  f"  {p['kernel_ns']/1e6:.3f} ms kernel replay" + ("  [checkpoint]" if hit else ""))
            explain(data, args.top)
            if args.engine:
                data["measurements"] = measure_original(project, data, work, args.engine, args.repeat)
                print(measurements_text(data["measurements"]))
            if args.json:
                write_report(args.json, args.command, data)
            return 0
        if args.hints and (args.only or args.passes):
            raise Rejected("hints", "--hints selects whole proofs and cannot be combined with --pass or --only")
        result = build_package(project, args.out, work, engines=args.engine or ["nanoda", "leanchecker"],
                               repeats=args.repeat, consumer=args.check, only=args.only, passes=args.passes,
                               hints=read(args.hints) if args.hints else None)
        if result["accepted"]:
            print(f"Accepted {len(result['contract']['changed'])} changed proofs in {args.out}")
            return 0
        print("Original emitted. " + ". ".join(result["reasons"]))
        return 2 if args.require_change else 0
    except (Rejected, ValueError, OSError, KeyError) as exc:
        print(f"proofspeed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
