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


if __name__ == "__main__":
    main()
