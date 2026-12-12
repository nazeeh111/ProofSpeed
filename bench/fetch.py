"""Materialize exactly the recorded Git objects, leaving user checkouts alone."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

PINS = json.loads(Path(__file__).with_name("pins.json").read_text())


def checkout(root, url, commit):
    if not url.startswith("https://github.com/") or len(commit) != 40:
        raise ValueError("expected a pinned public GitHub dependency")
    root.mkdir(parents=True, exist_ok=True)

    def git(*args):
        return subprocess.check_output(["git", *args], text=True, cwd=root).strip()

    if not (root / ".git").exists():
        git("init", "-q")
        git("remote", "add", "origin", url)
        git("fetch", "--quiet", "--depth=1", "origin", commit)
        git("checkout", "-q", "--detach", "FETCH_HEAD")
    if git("rev-parse", "HEAD") != commit or git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError(f"dirty or unpinned checkout at {root.name}")
    print(root.name, commit, flush=True)


def materialize(root):
    manifest = json.loads((root / "lake-manifest.json").read_text())

    def get(dep):
        if not dep["name"].isalnum():
            raise ValueError("unsupported package path")
        checkout(root / ".lake/packages" / dep["name"], dep["url"], dep["rev"])

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(get, manifest["packages"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("kind", choices=["grh", "grh-compact", "tryAtEachStep", "lean4lean"])
    p.add_argument("root", type=Path)
    p.add_argument("--lean", default="4.36.0")
    a = p.parse_args()
    source = PINS["grh" if a.kind.startswith("grh") else a.kind]
    checkout(a.root, source["url"], source.get("rev") or source[a.lean])
    project = a.root / a.kind if a.kind.startswith("grh") else a.root
    if (project / "lean-toolchain").read_text().strip() != "leanprover/lean4:v" + a.lean:
        raise ValueError("unexpected toolchain")
    materialize(project)
