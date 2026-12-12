"""Rebuild and audit a distribution against its upstream project, ignoring recorded verdicts."""
from __future__ import annotations

import gzip
from pathlib import Path
import shutil
import tempfile

from .check import public_roots, required_checkers, sample, tools
from .optimize import annotate
from .package import package_files
from .project import Build, Project, module_path, safe_file
from .run import Rejected, read, sha


def check_map(rows, original, profile, changed, restored, module):
    """Recompute the reference and output sides, including a rolled-back installation."""
    if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
        raise Rejected("verify", "expected a module map, use verify-tree for a complete graph")
    before, after = ({d["name"]: d for d in obj["declarations"]} for obj in (original, profile))
    if (not all(isinstance(r.get("name"), str) for r in rows) or len(rows) != len(before)
            or {r["name"] for r in rows} != before.keys() or before.keys() != after.keys()):
        raise Rejected("verify", "declaration map coverage differs from the built module")
    if restored and changed:
        raise Rejected("verify", "rollback changed a proof in the original module")
    for row in rows:
        name = row["name"]
        old, new = before[name], after[name]
        expected = dict(output=name, module=module, original_nodes=old["value_nodes"],
                        axioms_before=old["axioms"], dependencies_before=old["local_dependencies"],
                        source=old["span"], owners=old["owners"])
        for k in ("kind", "universes", "type_hash", "kernel_replayed"):
            if old[k] != new[k]:
                raise Rejected("verify", f"declaration identity mismatch for {name}")
            expected[k] = old[k]
        if restored:
            # The map remains a history of the transformation. Only the original is present.
            observed = (new["value_nodes"], new["axioms"], new["local_dependencies"], new["span"], new["owners"])
            if observed != (old["value_nodes"], old["axioms"], old["local_dependencies"], old["span"], old["owners"]):
                raise Rejected("verify", f"rollback differs from the original for {name}")
        else:
            expected.update(emitted_nodes=new["value_nodes"], axioms_after=new["axioms"],
                            dependencies_after=new["local_dependencies"], emitted_source=new["span"],
                            changed=name in changed)
        if any(k not in row or type(row[k]) is not type(v) or row[k] != v for k, v in expected.items()):
            raise Rejected("verify", f"declaration map mismatch for {name}")


def map_profile(project, build):
    frontend, _ = project.source_profile(build.source)
    return annotate(project.profile(build), frontend)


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
        baseline = Build(Path(tmp), project.file, project.cached_olean, project.env, {})
        project.require_resolution(project.module, baseline.olean, baseline.env, baseline.home)
        reference = map_profile(project, baseline)
        profile = map_profile(emitted, build)
        restored = sha(emitted.file) == state["original"] != state["emitted"]
        check_map(read(safe_file(root, Path("proofspeed/declarations.json"))), reference, profile,
                  set(local_counts[project.module]["changed"]), restored, project.module)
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
