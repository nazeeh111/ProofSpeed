"""Make raw timing rows legible in GitHub Checks, where messages have a 4 KiB limit.

Only normalized public measurements are included. The complete files stay
in the original workflow artifact. Each page identifies that file by SHA-256.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys

LABELS = {"screen", "geometry", "environment", "decision", "package-check", "original", "candidate",
          "compact", "model", "tryAtEachStep", "golf"}


def notice(label, body):
    text = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    if len(text.encode()) > 4000:
        raise ValueError(f"receipt too long: {label}")
    print(f"::notice title=ProofSpeed {label}::" + text.replace("%", "%25"), flush=True)


def shrink_sample(row):
    # Exclude repeated arrays of root names and preserve all numerical metrics.
    if isinstance(row, dict):
        return {k: shrink_sample(v) for k, v in row.items() if k != "roots"}
    return row


def describe(path, section):
    data = path.read_bytes()
    obj = json.loads(data)
    digest = hashlib.sha256(data).hexdigest()
    name = path.stem
    if section == "grh":
        if not re.fullmatch(r"(?:Lib\.[A-Za-z.]+|Main)", name):
            return
        prof = obj.get("frontend_profile", {}).get("profile", obj.get("profile", {}))
        rows = prof.get("declarations", [])
        top = sorted([d for d in rows if d.get("diagnostic")],
                     key=lambda d: -d["diagnostic"]["allocations"])[:5]
        summary = {k: obj.get(k) for k in ["edition", "upstream", "module", "lean", "source",
                   "source_stats", "compile", "repeats", "host", "cache", "pins"]}
        summary.update({"measurement_sha256": digest, "count": len(rows),
                        "closure_count": prof.get("closure_count"),
                        "proposals": len(obj.get("proposed", [])),
                        "theorems": sum(d["kind"] == "theorem" for d in rows),
                        "value_nodes": sum(d["value_nodes"] for d in rows),
                        "type_nodes": sum(d["type_nodes"] for d in rows),
                        "unfolds": sum((d.get("diagnostic") or {}).get("unfolds", 0) for d in rows),
                        "axioms": sorted({a for d in rows for a in d["axioms"]}),
                        "frontend": obj.get("frontend_profile", {}).get("frontend"),
                        "consumer": obj.get("consumer", {}).get("process"),
                        "root_count": len(obj.get("roots", [])),
                        "profile_failure": prof.get("failed"),
                        "frontend_failure": obj.get("frontend_profile", {}).get("failed")})
        notice(name, summary)
        notice(name + ".hot", [{"name": d["name"], "line": (d.get("span") or {}).get("line"),
              "allocations": d["diagnostic"]["allocations"], "unfolds": d["diagnostic"]["unfolds"],
              "top": d["diagnostic"]["reductions"][:4]} for d in top])
        for i, row in enumerate(obj.get("samples", [])):
            notice(f"{name}.round.{i+1}", shrink_sample(row))
        return
    if name not in LABELS:
        return
    if name in {"environment", "decision", "package-check", "geometry", "screen"} and section == "info":
        if name == "decision":
            edits = obj.pop("edits")
            obj["edit_count"] = len(edits)
            obj["affected_count"] = len(obj.pop("affected"))
            obj["changed_count"] = len(obj["changed"])
            if len(obj["changed"]) > 8:
                obj["changed"] = obj["changed"][:8]
            if obj.get("plan") is not None:
                obj["plan"]["rejected_count"] = len(obj["plan"].pop("rejected"))
            if obj["accepted"]:
                for i in range(0, len(edits), 6):
                    notice(f"edits.{i // 6}", edits[i:i+6])
        if name == "geometry" and obj.get("selected") == "lift" and "automatic" in obj:
            notice("automatic", obj.pop("automatic"))
        obj["measurement_sha256"] = digest
        notice(name, obj)
    elif name == section:
        if isinstance(obj, list):
            info, batches = {}, {name: obj}
        else:
            batches = obj.pop("samples", {})
            info = obj
        notice(name + ".meta", {"measurement_sha256": digest, **info})
        size = max((len(s) for s in batches.values()), default=0)
        for i in range(size):
            notice(f"{name}.round.{i+1}", {k: shrink_sample(rows[i]) for k, rows in batches.items() if i < len(rows)})


if __name__ == "__main__":
    directory, section = sys.argv[1:]
    for path in sorted(Path(directory).glob("*.json")):
        describe(path, section)
