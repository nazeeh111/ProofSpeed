"""Exercise the documented GRH install in a fresh directory, without an upstream checkout."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bench.cases import ROOT
from bench.collect import api, fetch
from bench.evidence import need
from bench.geometry.archives import registered
from bench.geometry.rebuild import recipe
from bench.grh import diagnostic
from bench.receipts import notice
from proofspeed_cli.project import module_path
from proofspeed_cli.run import read, save, sha


def smoke(folder, *args):
    command = ["lake", *args]
    print("Running", *command, flush=True)
    test = subprocess.run(command, cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if test.returncode or "declaration uses 'sorry'" in test.stdout:
        print(test.stdout[-3200:], flush=True)
        raise ValueError(test.stdout[-1300:] or f"failed {args[0]} ({test.returncode})")
    return test.stdout


def check_roots(text, check, declarations):
    expected = re.findall(r"(?m)^#print axioms ([\w.]+)$", check.read_text())
    need(expected and len(set(expected)) == len(expected), "missing or duplicated API checks")
    rows = {d["name"]: d for d in declarations}
    for name in expected:
        entry = re.escape(name)
        hit = re.search("'" + entry + r"' depends on axioms: \[([^\]]*)\]", text)
        if hit:
            actual = sorted(x.strip() for x in hit[1].split(","))
        elif f"'{name}' does not depend on any axioms" in text:
            actual = []
        else:
            raise ValueError("missing printed axioms for " + name)
        need(actual == sorted(rows[name]["axioms_after"]), "different axioms for " + name)
    return expected


def install(name, package):
    info = registered()[name + ".tar.gz"]
    need(not (package / ".lake").exists(), "requires freshly extracted sources")
    pins = {key: sha(package / key) for key in ("lakefile.toml", "lake-manifest.json", "lean-toolchain")}
    package_name = tomllib.loads((package / "lakefile.toml").read_text())["name"]
    check = package / "proofspeed/Check.lean"
    declarations = read(package / "proofspeed/declarations.json")
    smoke(package, "exe", "cache", "get")
    smoke(package, "build")
    record = smoke(package, "env", "lean", "proofspeed/Check.lean")
    expected = check_roots(record, check, declarations)
    for dep in read(package / "lake-manifest.json")["packages"]:
        path = package / ".lake/packages" / dep["name"]
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path, text=True).strip()
        need(head == dep["rev"], "dependency resolution drift")
    with tempfile.TemporaryDirectory(dir=package.parent) as tmp:
        client = Path(tmp)
        (client / ".lake").mkdir()
        (client / ".lake/packages").symlink_to(package / ".lake/packages", target_is_directory=True)
        shutil.copyfile(package / "lean-toolchain", client / "lean-toolchain")
        (client / "lakefile.toml").write_text(
            'name = "GRHClient"\ndefaultTargets = ["Client"]\n\n[[require]]\n'
            f'name = {json.dumps(package_name)}\npath = {json.dumps("../" + package.name)}\n'
            '\n[[lean_lib]]\nname = "Client"\n')
        shutil.copyfile(check, client / "Client.lean")
        smoke(client, "build")
        deps = smoke(client, "env", "lean", "--deps", "Client.lean")
        obj = package / ".lake/build/lib/lean" / module_path(info["module"]).with_suffix(".olean")
        need(obj.resolve() in {(client / item).resolve() for item in deps.splitlines() if item.endswith(".olean")},
             "client did not load the package")
        verified = smoke(client, "env", "lean", "Client.lean")
        need(expected == check_roots(verified, check, declarations), "missing client checks")
    need(all(sha(package / k) == value for k, value in pins.items()), "install changed a pin")
    notice("standalone", {"name": name, "archive_sha256": info["archive_sha256"], "package": package_name,
                          "workflow": os.environ["GITHUB_RUN_ID"], "commit": os.environ["GITHUB_SHA"],
                          "cache": "initially absent", "client": True, "axiom_checks": expected,
                          "pins": pins, "consumer_sha256": sha(check)})


def validate(record, info):
    need(record["name"] == info["package"] and record["client"] is True and
         record["archive_sha256"] == info["archive_sha256"] and record["cache"] == "initially absent",
         "incomplete stand-alone check")
    _, _, _, terms = recipe(info["package"])
    need(sorted(record["axiom_checks"]) == sorted(terms) and record["package"] == "GRH",
         "stand-alone verification omitted a transformed theorem")
    need(set(record["pins"]) == {"lakefile.toml", "lake-manifest.json", "lean-toolchain"}
         and str(record["workflow"]).isdigit() and re.fullmatch("[0-9a-f]{40}", record["commit"]),
         "incomplete installation pins")
    return record


def installations(packages):
    return {key: validate(read(ROOT / "results/install" / (info["package"] + ".json")), info)
            for key, info in packages.items()}


def collect(run):
    meta = api(f"actions/runs/{run}")
    need(meta["path"] == ".github/workflows/grh-package.yml" and meta["head_branch"] == "main"
         and meta["event"] == "workflow_dispatch" and meta["conclusion"] == "success", "unexpected run")
    [(job, receipts)] = list(fetch(run, ROOT / ".work/records"))
    rec = receipts["standalone"]
    need(str(run) == rec["workflow"] and meta["head_sha"] == job["ref"] == rec["commit"],
         "unexpected stand-alone job")
    info = registered()[rec["name"] + ".tar.gz"]
    validate(rec, info)
    path = ROOT / "results/install" / (rec["name"] + ".json")
    need(not path.exists() or read(path) == rec, "conflicting install receipt")
    save(path, rec)
    print(rec["name"], rec["package"], len(rec["axiom_checks"]), "axiom checks in a new client")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--install", nargs=2, metavar=("NAME", "DIR"))
    mode.add_argument("--collect", nargs="+", type=int)
    args = parser.parse_args()
    try:
        if args.install:
            install(args.install[0], Path(args.install[1]).resolve())
        else:
            for run in args.collect:
                collect(run)
    except Exception as exc:
        diagnostic("standalone", exc)
        raise
