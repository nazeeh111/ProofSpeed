"""Inventory both upstream module graphs without interpreting line counts as cost."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
PIN = json.loads((HERE / "pins.json").read_text())["grh"]


def clean(source):
    # Strip nested Lean block comments, line comments and strings, retaining newlines.
    depth = 0
    string = False
    i, out = 0, []
    while i < len(source):
        c = source[i]
        two = source[i:i + 2]
        if not string and two == "/-":
            depth += 1
            i += 2
            out.append(" ")
            continue
        if depth and two == "-/":
            depth -= 1
            i += 2
            continue
        if not depth and not string and two == "--":
            i = source.find("\n", i)
            if i < 0:
                break
            continue
        if not depth and string and c == "\\":
            i += 2
            continue
        if not depth and c == '"':
            string = not string
        out.append(c if (not string and not depth) or c == "\n" else " ")
        i += 1
    return "".join(out)


def closure(modules, name):
    seen = set()
    stack = [name]
    while stack:
        cur = stack.pop()
        if cur in seen or cur not in modules:
            continue
        seen.add(cur)
        stack.extend(modules[cur]["imports"])
    return seen


def describe(root):
    lean = (root / "lean-toolchain").read_text().strip()
    graph = json.loads((root / "lake-manifest.json").read_text())
    deps = {p["name"]: p["rev"] for p in graph["packages"]}
    if lean != "leanprover/lean4:v" + PIN["lean"] or deps["mathlib"] != PIN["mathlib"]:
        raise ValueError("unexpected upstream pins")
    modules = {}
    counts = Counter()
    for file in sorted((root / "src").rglob("*.lean")):
        name = ".".join(file.relative_to(root / "src").with_suffix("").parts)
        raw = file.read_bytes()
        text = raw.decode()
        src = clean(text)
        imports = re.findall(r"(?m)^\s*(?:public\s+)?import\s+(?:all\s+)?([\w.]+)", src)
        tokens = Counter(re.findall(r"\b(?:omega|grind|ring|norm_num|rfl|decide|native_decide|linarith|simp|sorry|admit)\b", src))
        counts.update(tokens)
        modules[name] = {"sha256": hashlib.sha256(raw).hexdigest(),
                         "bytes": len(raw), "lines": len(text.splitlines()),
                         "code_lines": sum(bool(line.strip()) for line in src.splitlines()),
                         "imports": imports, "tokens": dict(tokens)}
    reachable = closure(modules, "Main")
    if "Main" not in modules or not reachable:
        raise ValueError("missing Main")
    return {"lean": lean, "dependencies": deps, "modules": modules,
            "totals": {**{k: sum(m[k] for m in modules.values()) for k in ["lines", "bytes", "code_lines"]},
                       "tokens": counts, "module_count": len(modules), "reachable_from_main": len(reachable)}}


def inventory(root):
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    if head != PIN["rev"]:
        raise ValueError("unexpected grh-lean revision")
    subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", "grh/src", "grh-compact/src"],
                   cwd=root, check=True)
    return {"schema": 1, "upstream": PIN["url"], "revision": head,
            "method": "lexical source inventory, no checking times or verification inferred",
            "editions": {e: describe(root / e) for e in PIN["editions"]}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = inventory(args.checkout)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n")
    for edition, data in result["editions"].items():
        print(edition, data["totals"])
