"""Rebuild and audit a distribution against its upstream project, ignoring recorded verdicts."""
from __future__ import annotations

from pathlib import Path
import tempfile

from .check import public_roots, sample, tools
from .package import package_files
from .project import Build, Project, module_path, safe_file
from .run import Rejected, read, sha


def verify(project: Project, package: Path, work: Path, engines, consumer: Path | None = None):
    """Require a caller-supplied reference. Never treat a packaged backup as authority."""
    if not {"lean4lean", "nanoda"}.intersection(engines):
        raise Rejected("checker", "an independent implementation is required")
    root = package.resolve()
    path = Path("proofspeed/state.json")
    state = read(safe_file(root, path))
    if state["module"] != project.module or state["original"] != sha(project.file):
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
        roots = public_roots(profile)
        checks = sample(emitted, build, roots, paths, validate=True)
        smoke = consumer or safe_file(root, Path("proofspeed/Check.lean"))
        if consumer:
            downstream = emitted.downstream(build, consumer)
        else:
            text, cost = emitted.run("downstream", [emitted.bin / "lean", "-j1", smoke])
            if "declaration uses 'sorry'" in text:
                raise Rejected("downstream", "consumer contains an admission")
            downstream = {"process": cost, "sha256": sha(smoke),
                          "axioms": [s for s in text.splitlines() if "axioms" in s]}
        return {"schema": 1, "module": project.module, "lean": project.version,
                "original": sha(project.file), "emitted": sha(emitted.file), "contract": local_counts,
                "consumer": downstream, "checks": checks,
                "checkers": {k: sha(v) for k, v in paths.items()},
                "axioms": {d["name"]: d["axioms"] for d in profile["declarations"]
                           if d["name"] in roots}}
