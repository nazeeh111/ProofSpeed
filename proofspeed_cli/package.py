"""Emit a separate Lake package. Rollback refuses to clobber later edits."""
from __future__ import annotations

import difflib
import json
import os
from pathlib import Path
import shutil
import tempfile

from .project import Project, module_path, safe_file
from .run import Rejected, digest, read, save, sha


def package_files(project: Project, profile):
    """Follow target-local imports only. Do not copy a checkout or build cache."""
    yield project.file
    root = project.path / project.src
    seen = {project.module}
    pending = list(profile["imports"])
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        try:
            path = module_path(name).with_suffix(".lean")
        except Rejected:
            continue
        if not (root / path).is_file():
            continue
        source = safe_file(project.path, project.src / path)
        yield source
        deps, _ = project.run("imports", [project.bin / "lean", "--deps", source])
        for dep in deps.splitlines():
            item = Path(dep.strip())
            if not item.is_absolute():
                item = project.path / item
            try:
                local = item.resolve().relative_to(project.path / ".lake/build/lib/lean")
            except ValueError:
                continue
            if local.suffix == ".olean":
                pending.append(".".join(local.with_suffix("").parts))


def lake_config(project: Project) -> str:
    # A selected sub-library can have different roots from the whole input.
    # Rebuild just the selected root and its local imports.
    m = read(project.path / "lake-manifest.json")
    q = lambda s: json.dumps(s, ensure_ascii=False)
    lib = project.module.split(".")[0]
    lines = [f'name = {q(project.lake["name"])}',
             f'defaultTargets = [{q(lib)}]', f'moreLeanArgs = {q(project.flags)}']
    if project.args:
        lines += ["", "[leanOptions]"]
        for arg in project.args:
            key, value = arg.split("=", 1)
            lines.append(f"{key} = {value}")
    for d in m["packages"]:
        if not d.get("inherited"):
            if d.get("subDir") or not d["url"].startswith("https://") or "@" in d["url"]:
                raise Rejected("package", "dependency must be rooted at a public HTTPS URL")
            lines += ["", "[[require]]", f'name = {q(d["name"])}',
                      f'git = {q(d["url"])}', f'rev = {q(d["rev"])}']
    lines += ["", "[[lean_lib]]", f"name = {q(lib)}", f"roots = [{q(project.module)}]"]
    return "\n".join(lines) + "\n"


def unified(name, before, after):
    return "".join(difflib.unified_diff(before.decode().splitlines(True),
                                        after.decode().splitlines(True),
                                        "a/" + name, "b/" + name))


def emit(project, report, before, after, destination, consumer=None):
    out = destination.absolute()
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
        (root / "lakefile.toml").write_text(lake_config(project), encoding="utf8")
        for source in package_files(project, report["original"]["profile"]):
            rel = source.relative_to(project.path / project.src)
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
