"""Emit a separate Lake package. Rollback refuses to clobber later edits."""
from __future__ import annotations

import difflib
import json
import os
from pathlib import Path
import shutil
import tempfile

from .project import Project, library, module_path, options, path_entry, safe_file
from .run import Rejected, digest, read, save, sha


def package_files(project: Project):
    """Resolve the reachable source graph from Lake outputs, including srcDir overrides."""
    root = project.path / ".lake/build/lib/lean"
    pending = [project.module]
    files = {}
    while pending:
        name = pending.pop()
        if name in files:
            continue
        source = project.traced_source(name)
        files[name] = source
        deps, _ = project.run("imports", [project.bin / "lean", "--deps", source])
        for dep in deps.splitlines():
            if not dep.endswith(".olean"):
                continue
            item = (project.path / dep).resolve()
            if item.is_relative_to(root):
                rel = item.relative_to(root).with_suffix("")
                pending.append(".".join(rel.parts))
    return files


def lake_config(project: Project, modules) -> str:
    """Restrict build targets to the actual closure and preserve per-library options."""
    m = read(project.path / "lake-manifest.json")
    def q(value):
        return json.dumps(value, ensure_ascii=False)

    groups = {}
    for name in modules:
        lib = library(project.lake, name).get("name", name.split(".")[0])
        groups.setdefault(lib, []).append(name)
    target = library(project.lake, project.module).get("name", project.module.split(".")[0])
    lines = [f'name = {q(project.lake["name"])}', f'defaultTargets = [{q(target)}]']
    for d in m["packages"]:
        if not d["url"].startswith("https://") or any(ch in d["url"] for ch in "@?#"):
            raise Rejected("package", "dependency must be a public HTTPS URL without credentials")
        if not d.get("inherited"):
            if d.get("subDir"):
                raise Rejected("package", "unsupported dependency subdirectory")
            lines += ["", "[[require]]", f'name = {q(d["name"])}',
                      f'git = {q(d["url"])}', f'rev = {q(d["rev"])}']
    for lib, names in sorted(groups.items()):
        flags, args, _ = options(project.lake, names[0])
        lines += ["", "[[lean_lib]]", f"name = {q(lib)}", f"roots = {q(sorted(names))}",
                  f"moreLeanArgs = {q(flags)}"]
        if args:
            lines.append("[lean_lib.leanOptions]")
            for arg in args:
                key, value = arg.split("=", 1)
                lines.append(f"{key} = {value}")
    return "\n".join(lines) + "\n"


def verify_staged(project, source_root, sandbox, modules, expected):
    """Build the distribution from its own files, outside any input search path."""
    shutil.copytree(source_root, sandbox)
    path_entry(sandbox)
    # Reuse only the pinned external dependency store. The source distribution
    # contains no links or caches. Its own modules are rebuilt from scratch.
    if read(sandbox / "lake-manifest.json")["packages"]:
        project.check_dependencies()
        (sandbox / ".lake").mkdir()
        (sandbox / ".lake/packages").symlink_to(project.path / ".lake/packages", target_is_directory=True)
    env = {k: v for k, v in project.env.items() if k not in {
        "LEAN_PATH", "LEAN_SRC_PATH", "LAKE_PACKAGES", "LAKE_CONFIG", "LAKE_CONFIG_FILE"}}
    _, build_cost = project.run("package", ["lake", "build"], cwd=sandbox, env=env)
    log, import_cost = project.run("package-import", ["lake", "env", "lean", "-j1",
                                                  "proofspeed/Check.lean"], cwd=sandbox, env=env)
    if "declaration uses 'sorry'" in log:
        raise Rejected("package-import", "consumer contains an admission")
    search, _ = project.run("package-env", ["lake", "env", "printenv", "LEAN_PATH"],
                            cwd=sandbox, env=env)
    paths = [path_entry((sandbox / p).resolve()) for p in search.strip().split(os.pathsep) if p]
    if str(project.path / ".lake/build/lib/lean") in paths:
        raise Rejected("package", "input build leaked into the distribution")
    check_env = dict(env, LEAN_PATH=os.pathsep.join(paths))
    objdir = sandbox / ".lake/build/lib/lean"
    project.require_resolution(project.module, objdir / project.rel.with_suffix(".olean"),
                               check_env, sandbox)
    counts = {}
    for name in modules:
        rel = module_path(name).with_suffix(".olean")
        left = expected.olean if name == project.module else project.path / ".lake/build/lib/lean" / rel
        right = objdir / rel
        if not right.is_file():
            raise Rejected("package", f"missing built dependency {name}")
        # Structural equality of all proof bodies is required here too. The
        # measured objects and the clean package must describe the same proof.
        result, _ = project.json("package-contract", [project.probe, "compare", left, right],
                                 env=check_env, cwd=sandbox)
        if result.get("changed") != []:
            raise Rejected("package-contract", f"proof drift while packaging {name}")
        counts[name] = result["checked"]
    return {"build": build_cost, "import": import_cost, "checked": counts,
            "consumer_sha256": sha(sandbox / "proofspeed/Check.lean")}


def unified(name, before, after):
    return "".join(difflib.unified_diff(before.decode().splitlines(True),
                                        after.decode().splitlines(True),
                                        "a/" + name, "b/" + name))


def emit(project, report, before, after, destination, expected, consumer=None):
    out = destination.absolute()
    path_entry(out.resolve())
    if out.exists() or out.is_symlink():
        raise Rejected("output", f"refusing to overwrite {out}")
    if project.file.read_bytes() != before:
        raise Rejected("output", "original changed during the run")
    project.verify_pins()
    out.parent.mkdir(parents=True, exist_ok=True)
    # Keep the publication candidate isolated until its contents are complete.
    with tempfile.TemporaryDirectory(prefix=".proofspeed-", dir=out.parent, ignore_cleanup_errors=True) as tmp:
        root = Path(tmp) / "package"
        root.mkdir()
        for name in ["lean-toolchain", "lake-manifest.json"]:
            shutil.copyfile(project.path / name, root / name)
        modules = package_files(project)
        (root / "lakefile.toml").write_text(lake_config(project, modules), encoding="utf8")
        for name, source in modules.items():
            rel = module_path(name).with_suffix(".lean")
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(after if source == project.file else source.read_bytes())
        rel = project.rel.with_suffix(".lean")
        checks = root / "proofspeed"
        checks.mkdir()
        (checks / "original.txt").write_bytes(before)
        (checks / "change.diff").write_text(unified(str(rel), before, after), encoding="utf8")
        check = f"import {project.module}\n" + (consumer.read_text(encoding="utf8") if consumer else "")
        (checks / "Check.lean").write_text(check, encoding="utf8")
        report["staged"] = verify_staged(project, root, Path(tmp) / "verify", modules, expected)
        project.verify_pins()
        save(checks / "report.json", report)
        save(checks / "declarations.json", report["declarations"])
        save(checks / "state.json", dict(schema=1, file=str(rel), module=project.module,
                                         original=digest(before), emitted=digest(after)))
        try:
            root.rename(out)
        except PermissionError:
            # Some macOS sandbox profiles allow new files but deny directory
            # renames. Reserve the output exclusively and write its Lake entry
            # point last so an interrupted copy is never a usable package.
            out.mkdir()
            for item in root.iterdir():
                if item.name == "lakefile.toml":
                    continue
                if item.is_dir():
                    shutil.copytree(item, out / item.name)
                else:
                    shutil.copyfile(item, out / item.name)
            with (out / "lakefile.toml").open("xb") as f:
                f.write((root / "lakefile.toml").read_bytes())


def rollback(out: Path):
    root = out.resolve()
    state = read(safe_file(root, Path("proofspeed/state.json")))
    rel = module_path(state["module"]).with_suffix(".lean")
    if state["schema"] != 1 or str(rel) != state["file"]:
        raise Rejected("rollback", "invalid package manifest")
    source = safe_file(root, rel)
    old = safe_file(root, Path("proofspeed/original.txt"))
    if sha(old) != state["original"] or sha(source) not in {state["emitted"], state["original"]}:
        raise Rejected("rollback", "modified file or backup, refusing to overwrite")
    if sha(source) == state["original"]:
        return False
    with tempfile.NamedTemporaryFile(dir=source.parent, delete=False) as dst:
        dst.write(old.read_bytes())
    shutil.copymode(source, dst.name)
    os.replace(dst.name, source)
    return True
