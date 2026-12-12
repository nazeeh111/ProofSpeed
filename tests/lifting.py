"""Lift a representative law on an indexed quotient, then check the exact edit."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from proofspeed_cli.compiler import inspect_source
from proofspeed_cli.optimize import apply, proposals
from proofspeed_cli.project import Project


def main():
    (ROOT / ".work").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / ".work", ignore_cleanup_errors=True) as folder:
        root = Path(folder).resolve()
        (root / "lean-toolchain").write_bytes((ROOT / "lean-toolchain").read_bytes())
        (root / "lakefile.toml").write_text('name = "lifting"\n[[lean_lib]]\nname = "Demo"\n')
        raw = (ROOT / "tests/Quotient.lean").read_bytes()
        (root / "Demo.lean").write_bytes(raw)
        subprocess.run(["lake", "resolve-deps"], cwd=root, check=True)
        p = Project(root, "Demo", 1200)
        old = p.compile(raw, root / "old")
        profile = inspect_source(p, old)["profile"]
        name = "Catalog.Tag.shift_id"
        before = next(d for d in profile["declarations"] if d["name"] == name)
        print("Representative law", before["lifting"], before["diagnostic"]["unfolds"], flush=True)
        assert before["lifting"] == {"injection": "Catalog.Box.tag", "map": "Catalog.Tag.shift_tag",
                                     "law": "Catalog.Box.shift_id"}
        edits = proposals(raw, profile, passes=["lift"])
        assert [e.name for e in edits] == [name]
        new = p.compile(apply(raw, edits), root / "new")
        after = next(d for d in p.profile(new)["declarations"] if d["name"] == name)
        print("Rewritten", after["diagnostic"]["unfolds"], after["axioms"], flush=True)
        assert after["diagnostic"]["unfolds"] < before["diagnostic"]["unfolds"]
        assert not before["axioms"] and not after["axioms"]
        assert p.compare(old, new)["changed"] == [name]
        print("PASS lifted quotient law without extra declarations or axioms", flush=True)


if __name__ == "__main__":
    main()
