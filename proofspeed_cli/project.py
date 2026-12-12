"""Pinned Lake environment and isolated source/olean trees for a single module."""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import tomllib

from .run import Rejected, digest, last_json, measure, read, sha

ROOT = Path(__file__).resolve().parents[1]
MODULE = re.compile(r"[^\W\d]\w*(?:\.[^\W\d]\w*)*\Z")
PINS = {"4.36.0": "611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9",
        "4.35.0": "eb6cafb7290e8bd5f2937522d8d804f58f02bafc"}


def module_path(name: str) -> Path:
    if not MODULE.fullmatch(name):
        raise Rejected("input", f"expected an unquoted Lean module name, got {name!r}")
    return Path(*name.split("."))


def safe_file(root: Path, rel: Path) -> Path:
    path = root / rel
    if rel.is_absolute() or ".." in rel.parts or path.resolve() != path or not path.is_file():
        raise Rejected("input", f"missing or indirect package file {rel}")
    return path


def pins(project: Path) -> tuple[str, dict]:
    pin = safe_file(project, Path("lean-toolchain")).read_text().strip()
    version = pin.removeprefix("leanprover/lean4:v")
    if version not in PINS or pin != "leanprover/lean4:v" + version:
        raise Rejected("pin", f"unsupported lean-toolchain {pin}")
    lake = tomllib.loads(safe_file(project, Path("lakefile.toml")).read_text())
    if (project / "lakefile.lean").exists():
        raise Rejected("input", "ambiguous Lake configuration")
    manifest = read(safe_file(project, Path("lake-manifest.json")))
    for dep in manifest["packages"]:
        if dep.get("type") != "git" or not re.fullmatch("[a-f0-9]{40}", dep.get("rev", "")):
            raise Rejected("pin", "all dependencies need git revisions in lake-manifest.json")
    return version, lake


def options(lake: dict, module: str) -> tuple[list[str], list[str], Path]:
    packages = [x for x in lake.get("lean_lib", [])
                if x.get("name") == module.split(".")[0] or module in x.get("roots", [])]
    lib = packages[0] if packages else {}
    src = Path(lake.get("srcDir", ".")) / lib.get("srcDir", ".")
    if src.is_absolute() or ".." in src.parts:
        raise Rejected("input", "source root lies outside the package")
    flags, args = [], []
    for record in [lake, lib]:
        for flag in record.get("moreLeanArgs", []):
            if not re.fullmatch(r"--tstack=\d+", flag):
                raise Rejected("options", f"unsupported Lean flag {flag}")
            flags.append(flag)
        def visit(table, prefix=""):
            for key, value in table.items():
                name = prefix + key
                if isinstance(value, dict):
                    visit(value, name + ".")
                elif isinstance(value, (bool, int)) and value >= 0:
                    args.append(f"{name}={str(value).lower()}")
                else:
                    raise Rejected("options", f"unsupported Lean option {name}")
        visit(record.get("leanOptions", {}))
    return flags, args, src


@dataclass
class Build:
    home: Path
    source: Path
    olean: Path
    env: dict
    compile: dict

    def stats(self):
        data = self.source.read_bytes()
        return {"sha256": digest(data), "lines": len(data.splitlines()), "bytes": len(data),
                "olean_bytes": sum(f.stat().st_size for f in self.olean.parent.glob(self.olean.name + "*")
                                   if f.name in {self.olean.name, self.olean.name + ".private",
                                                 self.olean.name + ".server"})}


class Project:
    def __init__(self, path: Path, module: str, timeout: int, *, build=True):
        self.path = path.resolve()
        self.module = module
        self.rel = module_path(module)
        self.version, self.lake = pins(self.path)
        self.flags, self.args, self.src = options(self.lake, module)
        self.file = safe_file(self.path, self.src / self.rel.with_suffix(".lean"))
        self.timeout = timeout
        self.env = dict(os.environ, LEAN_NUM_THREADS="1")
        for key in ["LEAN_PATH", "LEAN_SRC_PATH", "LEAN_SYSROOT", "LEAN_OPTS", "ELAN_TOOLCHAIN"]:
            self.env.pop(key, None)
        self.pin_hashes = {k: sha(self.path / k) for k in
                           ["lean-toolchain", "lakefile.toml", "lake-manifest.json"]}
        sysroot = Path(self.run("toolchain", ["lean", "--print-prefix"])[0].strip())
        self.bin = sysroot / "bin"
        self.env["PATH"] = str(self.bin) + os.pathsep + self.env["PATH"]
        version = self.run("toolchain", [self.bin / "lean", "--version"])[0].strip()
        if f"version {self.version}," not in version or PINS[self.version] not in version:
            raise Rejected("pin", f"expected official Lean {self.version}, got {version}")
        self.probe = Path(os.getenv("PROOFSPEED_PROBE", ROOT / ".lake/build/bin/proofspeedProbe")).resolve()
        if not self.probe.is_file():
            raise Rejected("setup", "run lake build proofspeedProbe at the ProofSpeed root first")
        version_info = self.json("version", [self.probe, "version"])[0]
        if version_info.get("lean_commit") != PINS[self.version]:
            raise Rejected("pin", "build the probe with the same Lean version as the project")
        if build:
            self.run("lake-build", ["lake", "build", "+" + module])
        paths = self.run("lake-env", ["lake", "env", "printenv", "LEAN_PATH"])[0].strip()
        self.env["LEAN_PATH"] = os.pathsep.join(
            str((self.path / p).resolve()) for p in paths.split(os.pathsep) if p)
        self.verify_pins()
        self.cached_olean = self.path / ".lake/build/lib/lean" / self.rel.with_suffix(".olean")

    def verify_pins(self):
        if any(sha(self.path / k) != h for k, h in self.pin_hashes.items()):
            raise Rejected("pin", "Lake changed a pinned input during the build")

    def run(self, stage, argv, *, env=None, output=None, cwd=None):
        return measure(stage, argv, cwd or self.path, env or self.env,
                       timeout=self.timeout, output=output)

    def json(self, stage, argv, **kwargs):
        log, cost = self.run(stage, argv, **kwargs)
        return last_json(stage, log), cost

    def fingerprint(self):
        # Lake computes import closure hashes before checkpoint reuse. Direct flags,
        # artifacts and source are covered here, including hidden olean parts.
        base = self.cached_olean
        trace = base.with_suffix(".trace")
        hashes = {"pins": self.pin_hashes, "module": self.module, "source": sha(self.file),
                  "probe": sha(self.probe), "version": self.version,
                  "trace": sha(trace) if trace.exists() else None,
                  "objects": [sha(p) for p in sorted(base.parent.glob(base.name + "*")) if p.is_file()]}
        return digest(json.dumps(hashes, sort_keys=True).encode()), hashes

    def source_profile(self, path: Path):
        return self.json("frontend", [self.probe, "source", path, self.module, *self.args])

    def link_imports(self, lib: Path):
        """Lean resolves the entire first package prefix in one search root.

        Preserve sibling object files and directories from the input build.
        Never link the target module or publish this transient overlay.
        """
        base = self.path / ".lake/build/lib/lean"
        overlay = lib
        for index, part in enumerate(self.rel.parts[:-1]):
            base, overlay = base / part, overlay / part
            if not base.is_dir():
                continue
            next_part = self.rel.parts[index + 1]
            for entry in base.iterdir():
                if entry.name == next_part:
                    continue
                if index + 2 == len(self.rel.parts) and entry.name.startswith(next_part + "."):
                    continue
                if entry.is_dir() or entry.name.endswith((".olean", ".olean.private",
                                                          ".olean.server", ".ir", ".ir.sig")):
                    (overlay / entry.name).symlink_to(entry, target_is_directory=entry.is_dir())

    def compile(self, source: bytes, dest: Path) -> Build:
        src = dest / "src"
        lib = dest / "lib"
        path = src / self.rel.with_suffix(".lean")
        obj = lib / self.rel.with_suffix(".olean")
        path.parent.mkdir(parents=True, exist_ok=False)
        obj.parent.mkdir(parents=True, exist_ok=False)
        path.write_bytes(source)
        self.link_imports(lib)
        # The input project supplies imports only. Never write a candidate over
        # its cached original. Put exactly one variant first in the search path.
        env = dict(self.env, LEAN_PATH=str(lib) + os.pathsep + self.env["LEAN_PATH"])
        log, cost = self.run("compile", [self.bin / "lean", "-j1", *self.flags,
                             *["-D" + a for a in self.args], "-R", src, "-o", obj, path])
        if not obj.is_file() or "declaration uses 'sorry'" in log:
            raise Rejected("compile", "no object emitted or Lean reported an admission")
        return Build(dest, path, obj, env, cost)

    def profile(self, build: Build):
        data, cost = self.json("profile", [self.probe, "profile", build.olean], env=build.env)
        if data.get("lean_commit") != PINS[self.version]:
            raise Rejected("pin", "inconsistent kernel version")
        data["process"] = cost
        return data

    def compare(self, before: Build, after: Build):
        return self.json("contract", [self.probe, "compare", before.olean, after.olean])[0]

    def downstream(self, build: Build, check: Path | None):
        file = build.home / "Consumer.lean"
        contents = check.read_text(encoding="utf8") if check else ""
        file.write_text(f"import {self.module}\n" + contents, encoding="utf8")
        log, cost = self.run("downstream", [self.bin / "lean", "-j1", file], env=build.env)
        if "declaration uses 'sorry'" in log:
            raise Rejected("downstream", "consumer contains an admission")
        return {"sha256": sha(file), "process": cost}
