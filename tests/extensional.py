"""A much cheaper fieldwise proof must still fail if its axiom set grows."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from proofspeed_cli.compiler import inspect_source
from proofspeed_cli.optimize import apply, proposals
from proofspeed_cli.project import Project
from proofspeed_cli.run import Rejected


def main():
    (ROOT / ".work").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / ".work", ignore_cleanup_errors=True) as folder:
        root = Path(folder).resolve()
        (root / "lean-toolchain").write_bytes((ROOT / "lean-toolchain").read_bytes())
        (root / "lakefile.toml").write_text('name = "fields"\n[[lean_lib]]\nname = "Demo"\n')
        raw = (ROOT / "tests/Extensional.lean").read_bytes()
        (root / "Demo.lean").write_bytes(raw)
        subprocess.run(["lake", "resolve-deps"], cwd=root, check=True)
        p = Project(root, "Demo", 900)
        old = p.compile(raw, root / "old")
        profile = inspect_source(p, old)["profile"]
        name = "Extensional.record_size"
        d = next(d for d in profile["declarations"] if d["name"] == name)
        print("Detected", d.get("extensionality"), d["diagnostic"]["unfolds"], flush=True)
        assert d["extensionality"] == "Extensional.Record.ext"
        edits = proposals(raw, profile, passes=["ext"])
        assert [e.name for e in edits] == [name]
        new = p.compile(apply(raw, edits), root / "new")
        candidate = p.profile(new)
        decl = next(d for d in candidate["declarations"] if d["name"] == name)
        print("Rewritten", decl["diagnostic"]["unfolds"], decl["axioms"], flush=True)
        assert decl["diagnostic"]["unfolds"] < d["diagnostic"]["unfolds"]
        assert d["axioms"] == [] and decl["axioms"] == ["propext"]
        try:
            p.compare(old, new)
        except Rejected as exc:
            assert exc.stage == "contract" and "gains axiom propext" in str(exc), str(exc)
        else:
            raise AssertionError("accepted a cheaper proof that introduced propext")
        print("PASS cheaper fieldwise proof rejected for gaining propext")


if __name__ == "__main__":
    main()
