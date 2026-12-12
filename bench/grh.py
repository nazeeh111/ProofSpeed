"""Fresh-process checks of selected GRH modules. A partial build stays partial."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from proofspeed_cli.check import independent, lean4lean_count, public_roots, tools
from proofspeed_cli.compiler import describe, inspect_source
from proofspeed_cli.optimize import proposals
from proofspeed_cli.project import Project
from proofspeed_cli.run import Rejected, read, save, sha

PIN = read(Path(__file__).with_name("pins.json"))["grh"]


def diagnostic(label, exc):
    msg = str(exc)[-1500:].replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    print(f"::warning title=ProofSpeed {label}::{msg}", flush=True)


def phase(label, fn, state):
    try:
        print(f"Starting {label}", flush=True)
        state[label] = fn()
        return True
    except (Rejected, ValueError, OSError, KeyError) as exc:
        diagnostic(label, exc)
        state[label] = {"failed": getattr(exc, "stage", type(exc).__name__),
                        "process": getattr(exc, "metrics", None)}
        return False


def measure(project, out, repeats, full_export):
    project = project.resolve()
    for module in (["Main"] if full_export else PIN["targets"]):
        file = out / (module + ".json")
        r = {"edition": project.name, "upstream": PIN["rev"], "module": module,
             "repeats": repeats, "machine": platform.machine(), "source": sha(project / "src" / (module.replace(".", "/") + ".lean"))}
        save(file, r)
        print("Checking", module, flush=True)
        p = Project(project, module, 14400)
        r.update(describe(p))
        r["cache"]["build"] = "pinned Mathlib and local import objects present"
        save(file, r)
        with tempfile.TemporaryDirectory(dir=out, ignore_cleanup_errors=True) as tmp:
            build = p.compile(p.file.read_bytes(), Path(tmp))
            r["compile"] = build.compile
            r["source_stats"] = build.stats()
            if phase("frontend_profile", lambda: inspect_source(p, build), r):
                detail = r["frontend_profile"]["profile"]
                roots = public_roots(detail)
                r["proposed"] = [e.name for e in proposals(p.file.read_bytes(), detail)]
                r["unchanged"] = True
            else:
                phase("profile", lambda: p.profile(build), r)
                roots = public_roots(r["profile"]) if "declarations" in r["profile"] else []
            save(file, r)
            if full_export:
                roots = PIN["roots"]
            r["roots"] = roots
            if roots:
                lines = "\n".join("#print axioms " + root for root in roots)
                consumer = Path(tmp) / "Check.lean"
                consumer.write_text("import " + module + "\n" + lines + "\n")
                log, cost = p.run("consumer", [p.bin / "lean", "-j1", consumer], env=build.env)
                if any(bad in log for bad in ["sorryAx", "trustCompiler", "nativeDecide"]):
                    raise ValueError("unapproved axiom")
                r["consumer"] = {"process": cost, "axiom_log": [line for line in log.splitlines() if "axiom" in line]}
            save(file, r)
            samples = []
            r["samples"] = samples
            for i in range(repeats):
                sample = {"round": i + 1}
                samples.append(sample)

                def replay():
                    data, cost = p.json("lean", [p.probe, "replay", build.olean], env=build.env)
                    return {**data, **cost}

                def other_kernel():
                    path = tools(p, ["lean4lean"])["lean4lean"]
                    log, cost = p.run("lean4lean", [path, module], env=build.env)
                    return {**cost, "checked": lean4lean_count(log, sample.get("lean", {})),
                            "sha256": sha(path)}

                phase("lean", replay, sample)
                save(file, r)
                phase("lean4lean", other_kernel, sample)
                save(file, r)
                if roots:
                    engines = ["nanoda"]
                    if not full_export:
                        engines.append("leanchecker")
                    phase("closure", lambda: independent(p, build, roots, tools(p, engines)), sample)
                save(file, r)
            print("Measured", module, len(samples), "samples", flush=True)
    return True


def summary(directory):
    for file in sorted(directory.glob("*.json")):
        r = read(file)
        detail = r.get("frontend_profile", {}).get("profile", r.get("profile", {}))
        rows = detail.get("declarations", [])
        top = sorted([d for d in rows if d.get("diagnostic")],
                     key=lambda d: -d["diagnostic"]["allocations"])[:3]
        obj = {k: r.get(k) for k in ["edition", "upstream", "module", "lean", "source",
                                      "source_stats", "compile", "proposed", "repeats", "samples"]}
        obj.update({"report_sha256": sha(file), "count": len(rows),
                    "closure_count": detail.get("closure_count"),
                    "nodes": sum(d["value_nodes"] for d in rows),
                    "frontend": r.get("frontend_profile", {}).get("frontend"),
                    "hot": [{"name": d["name"], "diagnostic": d["diagnostic"],
                             "line": (d.get("span") or {}).get("line")} for d in top],
                    "consumer": r.get("consumer", {}).get("process")})
        message = json.dumps(obj, separators=(",", ":"))
        if len(message.encode()) <= 58000:
            print(f"::notice title=ProofSpeed {file.name}::" + message.replace("%", "%25"), flush=True)
        else:
            print(message, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if args.root.name not in PIN["editions"]:
        raise ValueError("expected grh or grh-compact")
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=args.root, text=True).strip() != PIN["rev"]:
        raise ValueError("unexpected checkout")
    try:
        measure(args.root, out, args.repeat, args.full)
    except Exception as exc:
        diagnostic("failure", exc)
        raise
