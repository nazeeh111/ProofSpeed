"""Publish readable diffs only when they re-create the measured source bytes.

The line ranges here are specific to the one upstream Git revision. Candidate
discovery and all actual package builds use Lean's syntax ranges instead.
"""
from pathlib import Path
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bench.geometry.rebuild import CASES, HERE, recipe
from bench.evidence import need
from proofspeed_cli.package import unified
from proofspeed_cli.run import digest

RANGES = {"grh": {"New.LineBundle.pull_comp": (619, 619), "New.LineBundle.pull_id": (622, 622),
                  "New.Pic.pull_comp": (975, 977), "New.Pic.pull_id": (980, 982)},
          "grh-compact": {"LineBundle.pull_comp": (25, 25), "LineBundle.pull_id": (27, 27),
                          "Pic.pull_comp": (119, 119), "Pic.pull_id": (121, 121),
                          "ProjSpace.exists_isHomogCoords": (226, 232)}}


def make(root, case):
    _, doc, _, terms = recipe(case)
    info = doc["data"]
    ed = info["screen"]["edition"]
    file = Path(ed) / "src" / Path(*info["screen"]["module"].split(".")).with_suffix(".lean")
    before = (root / file).read_bytes()
    need(digest(before) == info["screen"]["input"], "different source revision")
    lines = before.decode().splitlines(keepends=True)
    for name, term in sorted(terms.items(), key=lambda pair: RANGES[ed][pair[0]], reverse=True):
        start, end = RANGES[ed][name]
        header, sep, _ = lines[start - 1].partition(":= ")
        need(sep, "expected assignment")
        lines[start-1:end] = [header + sep + term.strip() + "\n"]
    new = "".join(lines).encode()
    need(digest(new) == info["decision"]["output_sha256"], f"wrong output digest for {case}")
    header = "# ProofSpeed changed the pullback proofs in this patch.\n" if case.endswith(("-ext", "-lift")) else ""
    return header + unified(str(file), before, new)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("upstream", type=Path)
    parser.add_argument("cases", nargs="+", choices=CASES)
    args = parser.parse_args()
    for case in args.cases:
        (HERE / (case + ".diff")).write_text(make(args.upstream, case))
        print("Verified", case)
