"""Verify the diagnostic adapter against a real set of compiled proofs."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bench.effects import measure
from proofspeed_cli.project import Project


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


if __name__ == "__main__":
    main()
