"""Resolve each cohort member from immutable, publicly licensed inputs."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from bench.fetch import checkout
from proofspeed_cli.run import read, sha

COHORT = read(HERE / "cohort.json")
CASES = COHORT["development"] | COHORT["held_out"] | COHORT["exploratory"] | COHORT["follow_up"] | COHORT["transfer"]


def prepare(case: str, directory: Path, checkout_path=None):
    spec = CASES[case]
    if case == "counts":
        return ROOT / spec["root"], ROOT
    upstream = Path(checkout_path).resolve() if checkout_path else directory / "source"
    checkout(upstream, "https://github.com/" + spec["repo"] + ".git", spec["rev"])
    src = upstream / spec["source"]
    if sha(src) != spec["sha256"]:
        raise ValueError(f"source mismatch for {case}")
    if spec["adapter"] == "project":
        return upstream, upstream
    # This file has no external imports. Copy exactly the selected source bytes.
    root = directory / "standalone"
    rel = Path(*spec["module"].split(".")).with_suffix(".lean")
    name = spec["module"].split(".")[0]
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, root / rel)
    (root / "lean-toolchain").write_text("leanprover/lean4:v" + COHORT["lean"] + "\n")
    manifest = {"version": "1.3.0", "packagesDir": ".lake/packages", "packages": [],
                "name": name, "lakeDir": ".lake", "fixedToolchain": False}
    (root / "lake-manifest.json").write_text(json.dumps(manifest) + "\n")
    opts = '[leanOptions]\npp.unicode.fun = true\nrelaxedAutoImplicit = false\n' if case == "raft" else ""
    (root / "lakefile.toml").write_text(
        f'name = "{name}"\ndefaultTargets = ["{name}"]\n{opts}\n[[lean_lib]]\nname = "{name}"\n')
    return root, upstream


def attribute(case: str, out: Path, upstream: Path):
    spec = CASES[case]
    if case == "counts":
        shutil.copyfile(ROOT / "LICENSE", out / "LICENSE")
        return
    src = upstream / spec["source"]
    license_file = next(d / "LICENSE" for d in src.parents if (d / "LICENSE").is_file())
    shutil.copyfile(license_file, out / "LICENSE")
    text = (f"Source: https://github.com/{spec['repo']}/blob/{spec['rev']}/{spec['source']}\n"
            f"Original file SHA-256: {spec['sha256']}\nLicense: {spec['license']}\n"
            f"Upstream Lean: {spec['upstream_lean']}. Packaged Lean: {COHORT['lean']}.\n"
            "Repackaged by ProofSpeed. See proofspeed/change.diff for proof-body changes.\n")
    (out / "UPSTREAM.txt").write_text(text)
    if (upstream / "NOTICE").is_file():
        shutil.copyfile(upstream / "NOTICE", out / "NOTICE")
