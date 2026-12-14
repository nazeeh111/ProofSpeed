"""Assemble and verify public assets from a clean committed Git tree.

This script never uploads. The release workflow runs the upload in a separate
job with no source build and no dependency checkout.
"""
from __future__ import annotations

import argparse
import gzip
import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import maps
from bench.bundles import verify_archive
from bench.cases import ROOT
from bench.distribution import released_checks
from bench.evidence import distribution
from bench.fullcheck import selection as complete_libraries
from bench.geometry.archives import downstream_checks, registered, validate, withheld
from bench.geometry.standalone import installations
from bench.projects import project_runs, run_index
from bench.recheck import entries as proof_entries
from bench.recheck import require
from proofspeed_cli import __version__
from proofspeed_cli.run import digest, read, save, sha

VERSION = "v" + __version__
ARCS = {"source": [], "libraries": ["checked", "LICENSE", "NOTICE"],
        "evidence": ["results", "bench", "proofspeed_cli", "docs", "LICENSE", "NOTICE"]}
PROOFS = ["counts", "raft"]
FIXED = {"ProofSpeed.html", "measurements.csv", "release.json", "SHA256SUMS"}
FORBIDDEN = {".lake", ".work", ".git", ".proofspeed", ".stackplus-review", ".DS_Store",
             "__pycache__", "node_modules", "auth.json", ".npmrc", ".ssh", ".aws", ".netrc"}


def arc_name(name):
    return f"ProofSpeed-{VERSION}-{name}.tar.gz"


def allowed(name):
    path = PurePosixPath(name)
    return not (path.is_absolute() or ".." in path.parts or set(path.parts) & FORBIDDEN
                or any(p.startswith((".env", ".proofspeed-")) for p in path.parts)
                or name.endswith((".pem", ".key", ".p12", ".pyc", ".olean", ".trace", ".log")))


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def archive(ref, paths, out):
    """Only include committed blobs. Never archive a working directory recursively."""
    with out.open("xb") as f, gzip.GzipFile(fileobj=f, filename="", mode="wb", mtime=0) as z:
        proc = subprocess.Popen(["git", "archive", "--format=tar", "--prefix=ProofSpeed/",
                                 ref, "--", *paths], cwd=ROOT, stdout=subprocess.PIPE)
        with proc.stdout:
            shutil.copyfileobj(proc.stdout, z)
        require(proc.wait() == 0, "git archive failed")


def manifest(root):
    return {f.name: {"bytes": f.stat().st_size, "sha256": sha(f)} for f in sorted(root.iterdir())
            if f.name not in {"release.json", "SHA256SUMS"}}


def git_tree(ref):
    """Read the committed blobs directly, independently of the working tree and tar writer."""
    require(git("rev-parse", "HEAD").decode().strip() == ref, "different Git checkout")
    entries = {}
    for line in git("ls-tree", "-r", "-z", ref).split(b"\0")[:-1]:
        info, path = line.split(b"\t", 1)
        mode, kind, oid = info.split()
        name = "ProofSpeed/" + path.decode()
        require(kind == b"blob" and mode in (b"100644", b"100755") and allowed(name),
                f"unexpected committed file {name}")
        entries[name] = (oid, mode == b"100755")
    # One batch instead of starting a Git process for each tracked file.
    raw = subprocess.check_output(["git", "cat-file", "--batch"], cwd=ROOT,
                                  input=b"".join(oid + b"\n" for oid, _ in entries.values()))
    stream = io.BytesIO(raw)
    tree = {}
    for name, (oid, executable) in entries.items():
        got, kind, size = stream.readline().split()
        body = stream.read(int(size))
        require((got, kind) == (oid, b"blob") and len(body) == int(size) and stream.read(1) == b"\n",
                f"wrong committed object for {name}")
        tree[name] = (digest(body), executable)
    require(tree and not stream.read(1), "incomplete Git inventory")
    return tree


def inspect_arc(path, ref, tree=None, paths=()):
    names = set()
    with tarfile.open(path, "r:gz") as tar:
        require(tar.pax_headers.get("comment") == ref, f"wrong Git revision in {path.name}")
        for item in tar:
            require((item.isdir() or item.isfile()) and allowed(item.name) and
                    not item.mode & 0o7000 and item.name.split("/")[0] == "ProofSpeed",
                    f"unexpected archive entry {item.name}")
            if item.isfile():
                require(item.name not in names, "duplicate archive entry")
                names.add(item.name)
                if tree is not None:
                    actual = digest(tar.extractfile(item).read()), bool(item.mode & 0o100)
                    require(tree.get(item.name) == actual, f"file differs from Git at {item.name}")
    if tree is not None:
        expected = {k for k in tree if not paths or k.split("/")[1] in paths}
        require(names == expected, f"file set differs from Git in {path.name}")
    return names


def reproduce_reports(out):
    """Regenerate the two public data files and checked-in tables from the evidence archive alone."""
    with tempfile.TemporaryDirectory(dir=out.parent, ignore_cleanup_errors=True) as folder:
        parent = Path(folder)
        with tarfile.open(out / arc_name("evidence"), "r:gz") as tar:
            for item in tar:
                if item.isdir():
                    continue
                require(item.isfile() and allowed(item.name) and item.name.startswith("ProofSpeed/"),
                        "unexpected evidence entry")
                file = parent / item.name
                file.parent.mkdir(parents=True, exist_ok=True)
                with file.open("xb") as dest:
                    shutil.copyfileobj(tar.extractfile(item), dest)
                trusted = ROOT / item.name.removeprefix("ProofSpeed/")
                require(trusted.resolve() == trusted and trusted.is_file() and sha(trusted) == sha(file),
                        f"evidence differs from the trusted source distribution at {item.name}")
        root = parent / "ProofSpeed"
        generated = ["results.md", "projects.md", "automatic.svg", "geometry.svg", "replay.svg"]
        hashes = {k: sha(root / "docs" / k) for k in generated}
        for command in ("tables", "project_tables", "figure", "report"):
            subprocess.run([sys.executable, "-I", "bench/" + command + ".py"], cwd=root, check=True)
        for k, prior in hashes.items():
            require(sha(root / "docs" / k) == prior, f"evidence failed to reproduce {k}")
        for k in ("ProofSpeed.html", "measurements.csv"):
            require(sha(root / "dist" / k) == sha(out / k), f"evidence failed to reproduce {k}")
        print("Reproduced both tables, all three figures, HTML and CSV from isolated evidence", flush=True)


def check_replay(name, proof, client):
    """Tie the public client and both axiom checks to the distributed declaration map."""
    package = ROOT / "checked" / name.capitalize() / "proofspeed"
    rows = proof_entries(name)
    changed = sorted(row["name"] for row in rows if row["changed"])
    sample = read(package / "report.json")["verification"]["candidate"][0]
    exported = sample["export"]
    require(changed and proof["changed"] == changed == proof["rollback_axioms_checked"]
            and proof["rollback_rebuilt"] is True and set(changed) <= set(client["axioms_checked"]),
            f"incomplete change, client or rollback checks for {name}")
    require(proof["checked"] == len(rows) and proof["roots"] == len(exported["roots"])
            and proof["source_sha256"] == read(package / "state.json")["emitted"]
            and proof["export_sha256"] == exported["sha256"]
            and proof["axioms"] == exported["axioms"] and proof["leanchecker"] is True
            and proof["lean4lean"] == sample["lean4lean"]["declarations"]
            and proof["nanoda"] == {"declarations": exported["declaration_count"],
                                    "axioms": exported["axioms"], "pretty_printer_errors": 0},
            f"replay differs from the checked {name} library")


def verify(out, ref, *, compare_git=False):
    packages = registered()
    runs = project_runs()
    complete, vetoes = complete_libraries(runs)
    files = {p.name for p in out.iterdir()}
    require(files == FIXED | packages.keys() | complete.keys() | {arc_name(k) for k in (*ARCS, "maps")}
            | {k + ".ndjson.gz" for k in PROOFS},
            f"unexpected file list {sorted(files)}")
    require(all(p.is_file() and not p.is_symlink() and p.stat().st_size for p in out.iterdir()),
            "asset is empty, indirect or not a regular file")
    record = read(out / "release.json")
    require(record["commit"] == ref and record["version"] == VERSION, "release identity mismatch")
    require(record["assets"] == manifest(out), "asset digest mismatch")
    require(record["grh_libraries"] == packages, "unexpected GRH package index")
    require(record["grh_installs"] == installations(packages), "unexpected GRH installation index")
    require(record["withheld"] == withheld(), "incorrect fallback record")
    require(record["grh_complete"] == complete and record["grh_complete_withheld"] == vetoes,
            "unexpected complete GRH package choices")
    require(record["grh_distribution_checks"] == released_checks(complete, runs),
            "wrong comparison of the full distribution with upstream")
    for name, pair in complete.items():
        verify_archive(out / name, pair["assembly"])
    require(record["grh_projects"] == run_index(runs), "wrong project verification index")
    require(record["grh_maps"] == maps.index(runs), "incorrect declaration map records")
    maps.verify(out / arc_name("maps"), runs)
    require(record["grh_imports"] == downstream_checks(packages), "unexpected GRH downstream checks")
    for name, info in packages.items():
        validate(out / name, info, record["grh_installs"][name])
    sums = "".join(f"{sha(out / name)}  {name}\n" for name in sorted(files - {"SHA256SUMS"}))
    require(sums == (out / "SHA256SUMS").read_text(), "checksum file mismatch")
    tree = git_tree(ref) if compare_git else None
    entries = {k: inspect_arc(out / arc_name(k), ref, tree, paths) for k, paths in ARCS.items()}
    if tree is not None:
        print(f"Compared all {len(tree)} tracked files and both subsets to Git {ref}", flush=True)
    require({"ProofSpeed/bin/proofspeed", "ProofSpeed/ProofSpeed.lean", "ProofSpeed/lean-toolchain"}
            <= entries["source"], "incomplete source archive")
    require(entries["libraries"] | entries["evidence"] <= entries["source"], "archive set mismatch")
    require({"ProofSpeed/results/grh/grh-compact-sample.json", "ProofSpeed/proofspeed_cli/tree.py",
             "ProofSpeed/bench/report.py", "ProofSpeed/bench/report.html"} <= entries["evidence"],
            "incomplete report inputs")
    reproduce_reports(out)
    for name in PROOFS:
        p = "ProofSpeed/checked/" + name.capitalize() + "/"
        require({p + "proofspeed/" + f for f in
                 ("declarations.json", "state.json", "report.json", "Check.lean", "change.diff", "original.txt")}
                <= entries["libraries"], "incomplete library archive")
        proof = record["replay"][name]
        check_replay(name, proof, record["replay"]["client"])
        require(digest(gzip.decompress((out / (name + ".ndjson.gz")).read_bytes())) ==
                proof["export_sha256"], "closure digest mismatch")
    require(record["replay"]["client"]["built"] is True, "client receipt missing")
    print(f"Verified {len(files)} assets for {VERSION} at {ref}", flush=True)
    print("SHA256SUMS", sha(out / "SHA256SUMS"), flush=True)


def build(out, work, grh=None):
    ref = git("rev-parse", "HEAD").decode().strip()
    require(not git("status", "--porcelain", "--untracked-files=no"), "tracked changes in build tree")
    require(not os.environ.get("GITHUB_SHA") or ref == os.environ["GITHUB_SHA"], "wrong checkout")
    for name in git("ls-files", "-z").decode().split("\0"):
        if name:
            require(allowed(name), f"excluded file {name}")
    replay = read(work / "recheck.json")
    out.mkdir(parents=True, exist_ok=False)
    for name, paths in ARCS.items():
        archive(ref, paths, out / arc_name(name))
    packages = registered()
    runs = project_runs()
    complete, vetoes = complete_libraries(runs)
    require(grh is not None, "supply --grh with the checked map directory")
    maps.bundle(grh / "maps", out / arc_name("maps"), runs)
    for name, pair in complete.items():
        require(grh is not None, "supply --grh for complete libraries")
        verify_archive(grh / name, pair["assembly"])
        shutil.copyfile(grh / name, out / name)
    for name, info in packages.items():
        require(grh is not None, "supply --grh with the checked package archive directory")
        validate(grh / name, info)
        shutil.copyfile(grh / name, out / name)
    for name in PROOFS:
        case = ROOT / "checked" / name.capitalize()
        report = distribution(name, case)
        require(report["performance_evidence"]["case"] == name and
                report["verification"]["candidate"][0]["export"]["sha256"] == replay[name]["export_sha256"],
                "export disagrees with published checks")
        shutil.copyfile(work / (name + ".ndjson.gz"), out / (name + ".ndjson.gz"))
    subprocess.run([sys.executable, ROOT / "bench/report.py", "--out", out], cwd=ROOT, check=True)
    save(out / "release.json", {"version": VERSION, "commit": ref, "schema": 1,
            "repository": "https://github.com/nazeeh111/ProofSpeed",
            "toolchains": {"libraries": "4.36.0", "grh": "4.35.0"},
            "pins": read(ROOT / "bench/pins.json"), "assets": manifest(out), "replay": replay,
            "grh_libraries": packages, "grh_imports": downstream_checks(packages),
            "grh_installs": installations(packages), "grh_projects": run_index(runs), "grh_maps": maps.index(runs),
            "grh_complete": complete, "grh_complete_withheld": vetoes,
            "grh_distribution_checks": released_checks(complete, runs),
            "withheld": withheld()})
    (out / "SHA256SUMS").write_text("".join(f"{sha(p)}  {p.name}\n" for p in sorted(out.iterdir())))
    verify(out, ref, compare_git=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("out", type=Path)
    cli.add_argument("--grh", type=Path, help="directory of hash-pinned GRH packages")
    cli.add_argument("--git-tree", action="store_true",
                     help="require the current checkout and match every Git archive member to its blob")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", type=Path, help="recheck output directory")
    mode.add_argument("--verify", metavar="SHA", help="expected source commit")
    args = cli.parse_args()
    if args.build:
        build(args.out.resolve(), args.build.resolve(), args.grh)
    else:
        verify(args.out.resolve(), args.verify, compare_git=args.git_tree)
