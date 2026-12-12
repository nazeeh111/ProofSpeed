"""End-to-end fallback with real Lean artifacts and a truncated export transport."""
from pathlib import Path
import tempfile
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from proofspeed_cli.compiler import build_package
from proofspeed_cli.project import Project


class Truncated(Project):
    def run(self, stage, argv, **opts):
        result = super().run(stage, argv, **opts)
        if stage == "export" and "candidate-" in str(opts["output"]):
            # Simulate damage after the stock exporter exits. No checker is replaced.
            opts["output"].write_bytes(b'{"meta":')
        return result


def main():
    p = Truncated(ROOT / "examples/Triangles", "Bench.Counts", 1200)
    (ROOT / ".work").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / ".work", ignore_cleanup_errors=True) as temp:
        root = Path(temp)
        out = root / "out"
        report = build_package(p, out, root / "work", engines=["nanoda", "leanchecker"],
                               repeats=1, consumer=p.path / "Check.lean", passes=["share"])
        assert report["failure"]["stage"] == "export"
        assert not report["accepted"] and report["staged"]["checked"]["Bench.Counts"]
        assert (out / "Bench/Counts.lean").read_bytes() == p.file.read_bytes()
        assert not (out / "proofspeed/change.diff").read_bytes()
        print("PASS truncated candidate export produced a rechecked, byte-identical fallback")
        blocked = root / "blocked"
        report = build_package(p, blocked, root / "work", engines=["nanoda"], repeats=3,
                               hints={"Counts.edges": "by native_decide"})
        assert not report["accepted"] and report["failure"]["stage"] == "hints"
        assert (blocked / "Bench/Counts.lean").read_bytes() == p.file.read_bytes()
        assert "native_decide" not in (blocked / "proofspeed/report.json").read_text()
        print("PASS forbidden hint was rejected before execution and original was emitted")


if __name__ == "__main__":
    main()
