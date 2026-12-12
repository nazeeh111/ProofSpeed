"""Exercise real checker scope and damaged closure handling with stock binaries."""
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from proofspeed_cli.check import sample, tools
from proofspeed_cli.project import Project
from proofspeed_cli.run import Rejected
from proofspeed_cli.verify import verify


class Torn(Project):
    def run(self, stage, argv, **kwargs):
        process = super().run(stage, argv, **kwargs)
        if stage == "export":
            out = kwargs["output"]
            data = out.read_bytes()
            # Keep all theorem records and their names present but break a term.
            old = b'{"ie":0,'
            assert old in data
            out.write_bytes(data.replace(old, b'{"ie":0,INVALID ', 1))
        return process


def main():
    (ROOT / ".work").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / ".work", ignore_cleanup_errors=True) as folder:
        temp = Path(folder).resolve()
        project = temp / "fixture"
        project.mkdir()
        (project / "lean-toolchain").write_bytes((ROOT / "lean-toolchain").read_bytes())
        (project / "lakefile.toml").write_text('name = "scope"\n[[lean_lib]]\nname = "Scope"\n')
        (project / "Scope.lean").write_text("""mutual
  inductive Tree where
    | node (xs : Forest)
  inductive Forest where
    | empty
    | more (t : Tree) (xs : Forest)
end
theorem different (x : Tree) (xs : Forest) : Forest.more x xs ≠ Forest.empty := by
  intro e
  cases e
""")
        subprocess.run(["lake", "resolve-deps"], cwd=project, check=True)
        p = Project(project, "Scope", 900)
        build = p.compile(p.file.read_bytes(), temp / "input")
        check = sample(p, build, ["different"], tools(p, ["lean4lean"]), validate=True)
        assert check["lean"]["replayed"] > check["lean4lean"]["declarations"]
        assert check["lean"]["replay_commands"] == check["lean4lean"]["declarations"]
        print("PASS mutual inductive declarations and generated constants counted separately", flush=True)
        original = Project(ROOT / "examples/Triangles", "Bench.Counts", 900)
        output = temp / "damaged.ndjson"
        with patch("proofspeed_cli.verify.Project", Torn):
            try:
                verify(original, ROOT / "checked/Counts", temp, ["lean4lean"], export=output)
            except Rejected as exc:
                assert exc.stage == "leanchecker", str(exc)
            else:
                raise AssertionError("accepted damaged closure")
        assert not output.exists()
        print("PASS module-only request still checked exported bytes and rejected a damaged expression")


if __name__ == "__main__":
    main()
