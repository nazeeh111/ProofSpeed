"""Two siblings may independently emit a theorem under the same generated name."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from proofspeed_cli.inspect import replay_tree
from proofspeed_cli.project import Project
from proofspeed_cli.run import Rejected


def main():
    (ROOT / ".work").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / ".work", ignore_cleanup_errors=True) as folder:
        root = Path(folder).resolve()
        (root / "lean-toolchain").write_bytes((ROOT / "lean-toolchain").read_bytes())
        (root / "lakefile.toml").write_text('name = "twins"\n[[lean_lib]]\nname = "Twin"\n')
        (root / "Twin").mkdir()
        for name, body in [("First", "True.intro"), ("Other", "(fun h : True => h) True.intro"),
                           ("Untrusted", "by sorry")]:
            (root / "Twin" / (name + ".lean")).write_text(f"theorem copy : True := {body}\n")
        for mod, dep in [("Good", "Other"), ("Bad", "Untrusted")]:
            (root / "Twin" / (mod + ".lean")).write_text(
                f"import Twin.First\nimport Twin.{dep}\ntheorem usesCopy : True := copy\n")
        src = root / "Twin"
        (src / "Shared.lean").write_text("theorem common : True := True.intro\n")
        for label in ["Left", "Right", "Third"]:
            (src / f"{label}.lean").write_text(
                "import Twin.Shared\n"
                f"theorem only{label} : True := True.intro\n"
                f"theorem pair : True ∧ True := ⟨common, only{label}⟩\n")
        (src / "Mixed.lean").write_text(
            "import Twin.Left\nimport Twin.Right\nimport Twin.Third\n"
            "theorem usesPair : True ∧ True := pair\n")
        subprocess.run(["lake", "resolve-deps"], cwd=root, check=True)
        graph = replay_tree(Project(root, "Twin.Good", 1200), ["copy"])["tree"]
        assert graph["rechecked_duplicates"] == 1 and graph["replayed"] == 3, graph
        assert graph["axioms"] == [] and graph["used_by"] == {"copy": ["usesCopy"]}
        print("PASS stock replay and a separate check of the repeated theorem", flush=True)
        try:
            replay_tree(Project(root, "Twin.Bad", 1200))
        except Rejected as e:
            assert e.stage == "tree" and "sorryAx" in str(e), str(e)
        else:
            raise AssertionError("an admitted sibling copy evaded the graph audit")
        print("PASS admission in the second proof rejected", flush=True)
        p = Project(root, "Twin.Mixed", 1200)
        graph = replay_tree(p, ["pair", "common"])["tree"]
        assert graph["rechecked_duplicates"] == 2, graph
        assert graph["used_by"] == {"pair": ["usesPair"], "common": ["usesPair"]}, graph
        assert graph["axioms"] == [], graph
        print("PASS shared references across three different proof bodies", flush=True)
        for label in ["Left", "Right", "Third"]:
            try:
                replay_tree(p, ["only" + label])
            except Rejected as exc:
                assert exc.stage == "tree" and "ambiguous dependency" in str(exc), str(exc)
            else:
                raise AssertionError("reported an uncertain reference as definite")
        print("PASS ambiguous first, middle and final dependencies rejected", flush=True)


if __name__ == "__main__":
    main()
