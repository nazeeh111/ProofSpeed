"""Verify both map sides against real Lean outputs, then verify a restored copy."""
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from proofspeed_cli.package import rollback
from proofspeed_cli.project import Project
from proofspeed_cli.run import Rejected, read, save
from proofspeed_cli.verify import verify

ROOT = Path(__file__).resolve().parents[1]


def main():
    (ROOT / ".work").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / ".work", ignore_cleanup_errors=True) as tmp:
        work = Path(tmp)
        project = Project(ROOT / "examples/Triangles", "Bench.Counts", 1800)
        output = work / "copy"
        shutil.copytree(ROOT / "checked/Counts", output,
                        ignore=shutil.ignore_patterns(".lake", ".proofspeed"))
        path = output / "proofspeed/declarations.json"
        original = read(path)
        damaged = read(path)
        [entry] = [r for r in damaged if r["name"] == "Counts.handshakes"]
        entry["axioms_before"] = ["Classical.choice"]
        save(path, damaged)
        try:
            verify(project, output, work, ["nanoda"])
        except Rejected as exc:
            assert exc.stage == "verify" and "declaration map mismatch for Counts.handshakes" in exc.detail, exc
        else:
            raise AssertionError("accepted a forged original axiom allowance")
        print("PASS untrusted original allowance in map rejected", flush=True)
        save(path, original)
        assert rollback(output) and not rollback(output)
        restored = verify(project, output, work, ["lean4lean", "nanoda"])
        assert restored["restored"] and restored["emitted"] == restored["original"]
        assert not restored["contract"]["Bench.Counts"]["changed"]
        assert restored["axioms"]["Counts.handshakes"] == []
        assert restored["checks"]["nanoda"]["accepted"] and restored["checks"]["lean4lean"]["accepted"]
        print("PASS restored source, original map, empty axiom set, client and independent replay", flush=True)


if __name__ == "__main__":
    main()
