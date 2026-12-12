"""Check a multi-module rewrite, a changed dependency and a dishonest map."""
import gzip
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from proofspeed_cli.run import digest, read, save


def main():
    (ROOT / ".work").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / ".work", ignore_cleanup_errors=True) as temp:
        base = Path(temp)
        left, right = base / "before", base / "after"
        for d, src, fact in [(left, ROOT / "examples/Triangles", "handshakes"),
                             (right, ROOT / "checked/Counts", "edges")]:
            (d / "Bench").mkdir(parents=True)
            for f in ["lean-toolchain", "lake-manifest.json", "lakefile.toml"]:
                shutil.copyfile(ROOT / "examples/Triangles" / f, d / f)
            shutil.copyfile(src / "Bench/Counts.lean", d / "Bench/Counts.lean")
            (d / "Bench/Result.lean").write_text(
                f"import Bench.Counts\ntheorem total : Counts.pairs 768 = 294528 := Counts.{fact}\n")
        consumer = base / "client.lean"
        consumer.write_text("example : Counts.pairs 768 = 294528 := total\n#print axioms total\n")
        cmd = [ROOT / "bin/proofspeed", "verify-tree", left, "Bench.Result", right, "--check", consumer]
        report = base / "check.json"
        closure = base / "theorems.ndjson.gz"
        subprocess.run([*cmd, "--engine", "nanoda", "--engine", "lean4lean", "--engine", "leanchecker",
                        "--json", report, "--export", closure], check=True)
        rec = read(report)
        assert rec["counts"]["modules"] == 2 and rec["counts"]["changed"] == 4
        assert rec["changes"]["Bench.Result"]["changed"] == ["total"] and rec["axioms"] == {"total": []}
        assert len(rec["checks"]["lean4lean"]["processes"]) == 2
        assert rec["checks"]["lean4lean"]["modules"] == 2 and rec["checks"]["leanchecker"]["accepted"]
        assert rec["checks"]["nanoda"]["accepted"]
        assert rec["checks"]["export"]["sha256"] == digest(gzip.decompress(closure.read_bytes()))
        print("PASS standalone project comparison and exported closure", flush=True)
        mapping = base / "declarations.json"
        save(mapping, rec["declarations"])
        subprocess.run([*cmd, "--map", mapping], check=True)
        rec["declarations"]["Bench.Result"][0]["axioms"] = ["propext"]
        save(mapping, rec["declarations"])
        forged = subprocess.run([*cmd, "--map", mapping], text=True, capture_output=True)
        assert forged.returncode == 1 and "declaration map differs" in forged.stderr, forged
        print("PASS altered axiom ledger rejected", flush=True)
        # No new theorem is allowed even when the reachable result still checks.
        mod = right / "Bench/Counts.lean"
        mod.write_text(mod.read_text() + "\ntheorem extra : True := True.intro\n")
        bad = subprocess.run(cmd, text=True, capture_output=True)
        assert bad.returncode == 1 and "declaration set changed" in bad.stderr, bad
        print("PASS changed dependency rejected", flush=True)


if __name__ == "__main__":
    main()
