"""Verify the diagnostic adapter against a real set of compiled proofs."""
from pathlib import Path
import sys
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bench.effects import measure
from proofspeed_cli.project import Project
from proofspeed_cli.run import Rejected, sha
from proofspeed_cli.inspect import replay_tree
from bench.checkpoint import RestoredProject


def main():
    (ROOT / ".work").mkdir(exist_ok=True)
    project = ROOT / "checked/Counts"
    names = ["Counts.handshakes", "Counts.reversed", "Counts.downstream"]
    with tempfile.TemporaryDirectory(dir=ROOT / ".work", ignore_cleanup_errors=True) as folder:
        p = Project(project, "Bench.Counts", 1200)
        data = measure(project, p.module, names, ["Counts.edges"], Path(folder))
        assert data["repeat"] == {"changed": [], "checked": data["checked"]}
        assert [d["direct"] for d in data["proofs"]] == [["Counts.edges"], ["Counts.edges"], []]
        assert all(not d["axioms"] and d["line"] and d["allocations"] for d in data["proofs"])
        print("PASS fresh compilation and direct proof-value dependencies", flush=True)
        moved = Path(folder) / project.name
        shutil.copytree(project, moved, ignore=shutil.ignore_patterns(".proofspeed"))
        bound = RestoredProject(moved, p.module, 1200, {p.module: sha(p.file)})
        try:
            Project.traced_source(bound, p.module)
        except Rejected as exc:
            assert "ambiguous Lake source" in str(exc)
        else:
            raise AssertionError("a relocated trace was accepted without verification")
        tree = replay_tree(bound, ["Counts.edges"], declarations=True)["tree"]
        entries = tree["declarations"][p.module]
        assert len(entries) == data["checked"] and len(tree["used_by"]["Counts.edges"]) == 4
        assert all(d["axioms"] == [] for d in entries if d["kernel_replayed"])
        bound.file.write_text(bound.file.read_text() + "\n")
        try:
            bound.traced_source(p.module)
        except Rejected as exc:
            assert "source changed" in str(exc)
        else:
            raise AssertionError("modified source survived a checkpoint check")
        print("PASS verified relocated input hashes and rejected a source edit", flush=True)


if __name__ == "__main__":
    main()
