"""End-to-end checks for ambiguous source roots and aggregate imports."""
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from proofspeed_cli.compiler import inspect_source
from proofspeed_cli.package import emit
from proofspeed_cli.project import Project
from proofspeed_cli.run import Rejected


def create(root: Path):
    (root / "lean-toolchain").write_text((ROOT / "lean-toolchain").read_text())
    (root / "lakefile.toml").write_text('''
name = "layout"
defaultTargets = ["Api"]
[leanOptions]
maxHeartbeats = 200000
[[lean_lib]]
name = "Core"
srcDir = "core"
[[lean_lib]]
name = "Api"
roots = ["App"]
srcDir = "app"
[lean_lib.leanOptions]
maxHeartbeats = 400000
''')
    for path, text in {
        "core/Core/Base.lean": "def liftN (n : Nat) := n + 1",
        "app/App/Main/Base.lean": "import Core.Base\ntheorem fixture : liftN 3 = 4 := by decide",
        "app/App/Main.lean": "import App.Main.Base\ntheorem realApi : liftN 3 = 4 := by decide",
        "App/Main.lean": "theorem stale : True := True.intro",
        "app/App.lean": "import App.Main\ntheorem umbrella : liftN 3 = 4 := realApi",
    }.items():
        source = root / path
        source.parent.mkdir(exist_ok=True, parents=True)
        source.write_text(text + "\n")
    subprocess.run(["lake", "resolve-deps"], cwd=root, check=True)


def main():
    (ROOT / ".work").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / ".work", ignore_cleanup_errors=True) as folder:
        root = Path(folder).resolve()
        create(root)
        p = Project(root, "App.Main", 1200)
        assert p.file == root / "app/App/Main.lean"
        assert p.args == ["maxHeartbeats=400000"]
        original = p.file.read_bytes()
        try:
            p.compile(original, root / "cache:trial")
        except Rejected as e:
            assert e.stage == "path"
        else:
            raise AssertionError("ambiguous LEAN_PATH accepted")
        print("PASS path and Lake source selection", flush=True)
        consumer = root / "Consumer.lean"
        consumer.write_text("example : liftN 3 = 4 := realApi\n#print axioms realApi\n")
        before = p.compile(original, root / "before")
        profile = inspect_source(p, before)
        assert p.downstream(before, consumer)
        assert (before.home / "lib/App/Main/Base.olean").is_file()
        for key, text in [("fallback", original), ("changed", original.replace(b"by decide", b"fixture"))]:
            out = root / key
            build = p.compile(text, root / ("test-" + key))
            comparison = p.compare(before, build)
            assert bool(comparison["changed"]) == (key == "changed")
            # Exercise the package verifier independently of timing variability.
            report = {"original": profile, "declarations": []}
            emit(p, report, original, text, out, build, consumer)
            cfg = tomllib.loads((out / "lakefile.toml").read_text())
            assert len(cfg["lean_lib"]) == 2
            assert (out / "App/Main.lean").read_bytes() == text
            assert (out / "App/Main/Base.lean").is_file()
            assert (out / "Core/Base.lean").is_file()
            assert set(report["staged"]["checked"]) == {"Core.Base", "App.Main", "App.Main.Base"}
            assert not (out / ".lake").exists()
            print("PASS multi-library", key, flush=True)
        top = Project(root, "App", 1200)
        umbrella = top.compile(top.file.read_bytes(), root / "umbrella")
        assert top.downstream(umbrella, consumer)
        print("PASS child and root umbrella imports", flush=True)
        from proofspeed_cli.inspect import replay_tree, survey
        tree = replay_tree(top, ["realApi", "liftN", "fixture"])["tree"]
        names = [r["module"] for r in tree["modules"]]
        assert set(names) == {"App", "App.Main", "App.Main.Base", "Core.Base"}
        assert names[-2:] == ["App.Main", "App"]
        assert tree["kernel_ns"] > 0 and tree["replayed"] > 0
        assert tree["axioms"] == []
        assert tree["used_by"] == {"realApi": ["umbrella"], "liftN": ["umbrella"], "fixture": []}
        print("PASS graph replay distinguished type, proof and unused dependencies", flush=True)
        (root / "core/Core/Damaged.lean").write_text("theorem invalid : False := by sorry\n")
        (root / "app/App/Damaged.lean").write_text(
            "import Core.Damaged\ntheorem valid : True := True.intro\n")
        damaged = Project(root, "App.Damaged", 1200)
        try:
            replay_tree(damaged)
        except Rejected as exc:
            assert exc.stage == "tree" and "sorryAx" in str(exc), str(exc)
        else:
            raise AssertionError("unused admitted import not rejected")
        print("PASS graph replay rejected an admission in an unused sibling proof", flush=True)
        for hit in [False, True]:
            index = survey(top, root / "cache", root / "index.json")
            assert index["complete"]
            assert set(index["modules"]) == {"App", "App.Main", "App.Main.Base", "Core.Base"}
            assert all(entry["reused"] == hit for entry in index["modules"].values())
        print("PASS project survey and checkpoint reuse", flush=True)

        # Lose one checkpoint as if interrupted. Every complete sibling
        # must survive, even when the index itself is still present.
        entries = index["modules"]
        lost = "App.Main.Base"
        checkpoint = root / "cache" / entries[lost]["checkpoint"]
        checkpoint.rename(checkpoint.with_suffix(".interrupted"))
        resumed = survey(top, root / "cache", root / "index.json")
        assert resumed["complete"] and checkpoint.is_file()
        assert {k for k, v in resumed["modules"].items() if not v["reused"]} == {lost}
        print("PASS incomplete survey resumed only the missing profile", flush=True)

        # Keep names and statements intact. Only the edited file and its
        # importer should need new profiles. The importer's source is unchanged.
        p.file.write_bytes(original.replace(b"by decide", b"fixture"))
        refreshed = Project(root, "App", 1200)
        changed = survey(refreshed, root / "cache", root / "index.json")
        assert changed["complete"]
        affected = {"App", "App.Main"}
        assert {k for k, v in changed["modules"].items() if not v["reused"]} == affected
        for name, row in changed["modules"].items():
            assert (row["checkpoint"] != entries[name]["checkpoint"]) == (name in affected)
        assert changed["modules"]["App"]["source"]["sha256"] == entries["App"]["source"]["sha256"]
        print("PASS changed import invalidated its clients and preserved unrelated profiles", flush=True)


if __name__ == "__main__":
    main()
