from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .compiler import build_package, explain, profile
from .package import rollback
from .project import Project
from .run import Rejected, save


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
    p.add_argument("--top", type=positive, default=8)
    c = sub.add_parser("compile", parents=[common], help="write a separate checked Lake package")
    c.add_argument("-o", "--out", required=True, type=Path)
    c.add_argument("--check", type=Path, help="additional Lean consumer statements to check after importing the module")
    c.add_argument("--engine", action="append", choices=["nanoda", "lean4lean", "leanchecker"],
                   help="repeat to require multiple checkers (default nanoda and leanchecker)")
    c.add_argument("--repeat", type=positive, default=3)
    c.add_argument("--only", action="append", help="target a fully qualified theorem name")
    c.add_argument("--pass", dest="passes", action="append", choices=["share", "symmetry", "lemma", "decide", "certificate"])
    c.add_argument("--require-change", action="store_true", help="exit 2 on a safe fallback")
    r = sub.add_parser("rollback", help="restore the original proof file in an emitted package")
    r.add_argument("package", type=Path)
    return cli


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "rollback":
            print("Restored original" if rollback(args.package) else "Already original")
            return 0
        project = Project(args.project, args.module, args.timeout)
        work = (args.work or project.path / ".proofspeed").resolve()
        if args.command == "profile":
            data, hit = profile(project, work, fresh=args.fresh)
            p = data["profile"]
            print(f"{project.module}  {p['count']} declarations  {p['closure_count']:,} in closure"
                  f"  {p['kernel_ns']/1e6:.3f} ms kernel replay" + ("  [checkpoint]" if hit else ""))
            explain(data, args.top)
            if args.json:
                save(args.json, data)
            return 0
        result = build_package(project, args.out, work, engines=args.engine or ["nanoda", "leanchecker"],
                               repeats=args.repeat, consumer=args.check, only=args.only, passes=args.passes)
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
