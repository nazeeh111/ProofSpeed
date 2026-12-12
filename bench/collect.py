"""Reassemble timing tables from the public read-only receipt jobs.

The normalized rows are also usable after the original Actions artifacts expire.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from proofspeed_cli.run import read, save

REPO = "nazeeh111/ProofSpeed"


def api(endpoint):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{REPO}/{endpoint}"]))


def executed_jobs(run):
    """Resolve the original check IDs for jobs GitHub copied into a retry."""
    endpoint = f"actions/runs/{run}/jobs?per_page=100"
    current = api(endpoint)
    jobs = current["jobs"]
    if not jobs or len(jobs) != current["total_count"] or any(j["status"] != "completed" for j in jobs):
        raise ValueError("receipt job set incomplete")
    if all(j.get("run_attempt", 1) == 1 for j in jobs):
        return jobs
    # A failed-only rerun can assign new IDs to already successful jobs,
    # without copying their notices. Never borrow a different execution.
    history = api(endpoint + "&filter=all")
    if len(history["jobs"]) != history["total_count"]:
        raise ValueError("receipt job history incomplete")
    keys = ("run_id", "workflow_name", "name", "head_sha", "runner_id",
            "started_at", "completed_at", "status", "conclusion")
    result = []
    for job in jobs:
        matches = [row for row in history["jobs"] if str(row["run_id"]) == str(run)
                   and all(row[k] == job[k] for k in keys) and row["run_attempt"] <= job["run_attempt"]]
        if not any(row["id"] == job["id"] for row in matches):
            raise ValueError("job is missing from its own history")
        first = min(row["run_attempt"] for row in matches)
        [actual] = [row for row in matches if row["run_attempt"] == first]
        result.append(actual)
    return result


def fetch(run, cache):
    jobs = cache / f"jobs-{run}.json"
    if not jobs.exists():
        result = executed_jobs(run)
        save(jobs, [{"id": j["id"], "name": j["name"], "ref": j["head_sha"],
                     "conclusion": j["conclusion"]} for j in result])
    for job in read(jobs):
        if job["name"] == "select":
            continue
        if job["conclusion"] != "success":
            raise ValueError(f"failed receipt job {job['id']}")
        raw = cache / f"anno-{job['id']}.json"
        if not raw.exists():
            save(raw, api(f"check-runs/{job['id']}/annotations?per_page=100"))
        data = {}
        for row in read(raw):
            key = row.get("title") or ""
            if not key.startswith("ProofSpeed ") or row["annotation_level"] != "notice":
                continue
            key = key.removeprefix("ProofSpeed ")
            if key in data:
                raise ValueError("duplicate measurement label")
            data[key] = json.loads(row["message"])
        if not data:
            raise ValueError(f"empty receipt {job['id']}")
        yield job, data


def digest(obj):
    return hashlib.sha256((json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False)
                           + "\n").encode()).hexdigest()


def cohort(messages):
    if "screen" in messages:
        result = {"screen": messages["screen"], "decision": messages.get("geometry"), "blocks": {}}
        if "automatic" in messages:
            if not result["decision"] or "automatic" in result["decision"]:
                raise ValueError("ambiguous automatic proposal record")
            result["decision"]["automatic"] = messages["automatic"]
        for key in ["screen", "decision"]:
            if result[key] is not None:
                data = dict(result[key])
                if data.pop("measurement_sha256") != digest(data):
                    raise ValueError("geometry receipt differs from source artifact")
    else:
        result = header(messages)
    for k in sorted(x for x in messages if x.endswith(".meta")):
        name, values = block(messages, k)
        result["blocks"][name] = values
    if (result.get("decision") or {}).get("accepted") and not {"original", "candidate"} <= result["blocks"].keys():
        raise ValueError("missing release measurement block")
    return result


def header(messages):
    env = messages["environment"]
    if "decision" not in messages:
        if not any(k + ".meta" in messages for k in ["compact", "model", "tryAtEachStep", "golf"]):
            raise ValueError("missing compiler and baseline receipts")
        return {"environment": env, "blocks": {}}
    decision = messages["decision"]
    if env["case"] != decision["case"]:
        raise ValueError("case name mismatch")
    result = {"environment": env, "decision": decision,
              "package_check": messages.get("package-check"), "blocks": {}}
    if decision["accepted"]:
        edits = []
        for k in sorted((x for x in messages if x.startswith("edits.")), key=lambda x: int(x.split(".")[1])):
            edits.extend(messages[k])
        if len(edits) != decision["edit_count"]:
            raise ValueError("missing accepted edits")
        result["edits"] = edits
    return result


def block(messages, k):
    name = k.removesuffix(".meta")
    header = dict(messages[k])
    original_hash = header.pop("measurement_sha256")
    rows = defaultdict(list)
    for label, values in sorted(messages.items()):
        if not label.startswith(name + ".round."):
            continue
        for variant, row in values.items():
            rows[variant].append(row)
    for batch in rows.values():
        batch.sort(key=lambda s: s["round"])
        if [s["round"] for s in batch] != list(range(1, len(batch) + 1)):
            raise ValueError("incomplete round sequence")
    if name in ("original", "candidate"):
        reconstructed = rows[name]
    else:
        reconstructed = {**header, **({"samples": dict(rows)} if rows else {})}
    if digest(reconstructed) != original_hash:
        raise ValueError(f"receipt differs from artifact: {name}")
    return name, {"sha256": original_hash, "measurements": reconstructed}


def grh(messages):
    results = {}
    for name in sorted(k for k in messages if k + ".hot" in messages):
        summary = messages[name]
        if summary["module"] != name:
            raise ValueError("module identifier mismatch")
        results[name] = {"summary": summary, "hot": messages[name + ".hot"],
                         "samples": [messages[f"{name}.round.{j+1}"]
                                     for j in range(summary["repeats"])]}
    if not results:
        raise ValueError("no modules measured")
    return results


def collect(run, cache, out, source_run):
    for job, messages in fetch(run, cache):
        dataset = job["name"]
        if not re.fullmatch(r"(?:grh(?:-compact)?-(?:full|sample|pullbacks|combined|ext|lift)|grh-compact-geometry|proofspeed-[a-z0-9]+)", dataset):
            raise ValueError("unknown receipt job")
        data = cohort(messages) if dataset.startswith("proofspeed-") or "screen" in messages else grh(messages)
        if data.get("environment") and str(data["environment"]["workflow_run"]) != str(source_run):
            raise ValueError("wrong source run")
        record = {"schema": 1, "repository": REPO, "source_run": source_run,
                  "reader_run": run, "job": job, "data": data}
        target = out / (dataset + ".json")
        if target.exists() and read(target) != record:
            raise ValueError(f"refusing to overwrite a distinct measurement {target.name}")
        save(target, record)
        print("Verified", dataset, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("measurements", type=int)
    p.add_argument("reader", type=int)
    p.add_argument("--cache", type=Path, default=Path(".work/records"))
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    collect(args.reader, args.cache, args.out, args.measurements)
