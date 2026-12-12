"""Rebuild and audit a distribution against its upstream project, ignoring recorded verdicts."""
from __future__ import annotations

import gzip
from pathlib import Path
import shutil
import tempfile

from .check import public_roots, required_checkers, sample, tools
from .package import package_files
from .project import Build, Project, module_path, safe_file
from .run import Rejected, read, sha


def check_map(rows, profile, changed, restored):
    """Check the part of the declaration map observable from the reloaded output."""
    if not isinstance(rows, list):
        raise Rejected("verify", "expected a module map, use verify-tree for a complete graph")
    decls = profile["declarations"]
    lookup = {row["name"]: row for row in rows}
    if len(lookup) != len(rows) or set(lookup) != {d["name"] for d in decls}:
        raise Rejected("verify", "declaration map coverage differs from the built module")
    for d in decls:
        name = d["name"]
        row = lookup[name]
        if (row["output"] != name or any(row[k] != d[k] for k in
                ["kind", "universes", "type_hash", "kernel_replayed"]) or
                row["axioms_before" if restored else "axioms_after"] != d["axioms"] or
                row["dependencies_before" if restored else "dependencies_after"] != d["local_dependencies"] or
                (not restored and row["changed"] != (name in changed))):
            raise Rejected("verify", f"declaration map mismatch for {name}")


def write_export(file, target):
    """Preserve the exact, already checked bytes. Refuse to replace any existing file."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with file.open("rb") as raw, target.open("xb") as out:
        if target.suffix == ".gz":
            with gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as stream:
                shutil.copyfileobj(raw, stream)
        else:
            shutil.copyfileobj(raw, out)


def verify(project: Project, package: Path, work: Path, engines,
           consumer: Path | None = None, export: Path | None = None):
    """Require a caller-supplied reference. Never treat a packaged backup as authority."""
    engines = required_checkers(engines)
    root = package.resolve()
    path = Path("proofspeed/state.json")
    state = read(safe_file(root, path))
    if (state["schema"] != 1 or state["file"] != str(project.rel.with_suffix(".lean"))
            or state["module"] != project.module or state["original"] != sha(project.file)
            or sha(safe_file(root, Path("proofspeed/original.txt"))) != state["original"]):
        raise Rejected("verify", "wrong source module or original digest")
    emitted = Project(root, project.module, project.timeout)
    if (emitted.version != project.version or
            read(root / "lake-manifest.json")["packages"] != read(project.path / "lake-manifest.json")["packages"]):
        raise Rejected("verify", "dependency pins differ")
    if sha(emitted.file) not in {state["original"], state["emitted"]}:
        raise Rejected("verify", "distribution file has been edited since emission")
    inputs = package_files(project)
    outputs = package_files(emitted)
    if set(inputs) != set(outputs):
        raise Rejected("verify", "different local import closure")
    local_counts = {}
    for name, old in inputs.items():
        if name != project.module and sha(old) != sha(outputs[name]):
            raise Rejected("verify", f"source changed for import {name}")
        rel = module_path(name).with_suffix(".olean")
        before = project.path / ".lake/build/lib/lean" / rel
        after = root / ".lake/build/lib/lean" / rel
        result, _ = emitted.json("contract", [emitted.probe, "compare", before, after])
        if name != project.module and result["changed"]:
            raise Rejected("verify", f"unexpected proof change in dependency {name}")
        local_counts[name] = result
    paths = tools(emitted, engines)
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work, ignore_cleanup_errors=True) as tmp:
        build = Build(Path(tmp), emitted.file, emitted.cached_olean, emitted.env, {})
        emitted.require_resolution(project.module, build.olean, build.env, build.home)
        profile = emitted.profile(build)
        restored = sha(emitted.file) == state["original"] != state["emitted"]
        check_map(read(safe_file(root, Path("proofspeed/declarations.json"))), profile,
                  set(local_counts[project.module]["changed"]), restored)
        roots = public_roots(profile)
        checks = sample(emitted, build, roots, paths, validate=True)
        smoke = consumer or safe_file(root, Path("proofspeed/Check.lean"))
        if consumer:
            downstream = emitted.downstream(build, consumer)
        else:
            if not smoke.read_bytes().startswith(f"import {project.module}\n".encode()):
                raise Rejected("verify", "packaged consumer does not import the checked module")
            text, cost = emitted.run("downstream", [emitted.bin / "lean", "-j1", smoke])
            if "declaration uses 'sorry'" in text:
                raise Rejected("downstream", "consumer contains an admission")
            downstream = {"process": cost, "sha256": sha(smoke),
                          "axioms": [s for s in text.splitlines() if "axioms" in s]}
        if export:
            write_export(build.home / "closure.ndjson", export)
        return {"schema": 1, "module": project.module, "lean": project.version, "restored": restored,
                "original": sha(project.file), "emitted": sha(emitted.file), "contract": local_counts,
                "consumer": downstream, "checks": checks,
                "checkers": {k: sha(v) for k, v in paths.items()},
                "axioms": {d["name"]: d["axioms"] for d in profile["declarations"]
                           if d["name"] in roots}}
