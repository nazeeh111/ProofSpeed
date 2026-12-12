"""Fresh Lean4Lean process per module, with disjoint runner assignments."""
from __future__ import annotations

import os
import platform

from bench.collect import digest
from bench.evidence import need
from bench.receipts import notice
from bench.whole import plan
from proofspeed_cli.run import save
from proofspeed_cli.tree import checker_groups, local_receipt

FIELDS = ("declarations", "wall_ns", "peak_rss_bytes", "user_ns", "system_ns", "exit_code")
PARTS = 2
PAGE = 55


def assignment(edition, part, total=PARTS):
    need(type(total) is int and total in (2, 4), "unsupported assignment count")
    need(type(part) is int and 0 <= part < total, "invalid module partition")
    return sorted(plan(edition)[0])[part::total]


def verify_rows(rows, names, expected):
    need([r["module"] for r in rows] == names, "missing or reordered Lean4Lean checks")
    for row in rows:
        need(all(type(row[k]) is int and row[k] >= 0 for k in FIELDS)
             and row["declarations"] == expected[row["module"]] > 0
             and row["wall_ns"] > 0 and row["peak_rss_bytes"] > 0 and row["exit_code"] == 0,
             "unsuccessful or partial module check")


def pages(record):
    summary = {k: v for k, v in record.items() if k != "processes"}
    names = assignment(record["edition"], record["part"], record.get("partition_count", PARTS))
    need([row["module"] for row in record["processes"]] == names, "bad module order")
    packets = {"modules": {"digest": digest(record), "record": summary}}
    rows = [[row[k] for k in FIELDS] for row in record["processes"]]
    for i in range(0, len(rows), PAGE):
        packets[f"processes.{i//PAGE}"] = rows[i:i+PAGE]
    return packets


def restore(messages):
    head = messages["modules"]
    record = dict(head["record"])
    names = assignment(record["edition"], record["part"], record.get("partition_count", PARTS))
    values = [r for i in range((len(names)+PAGE-1)//PAGE) for r in messages[f"processes.{i}"]]
    record["processes"] = [{"module": n, **dict(zip(FIELDS, xs, strict=True))}
                           for n, xs in zip(names, values, strict=True)]
    need(digest(record) == head["digest"], "different individual process readings")
    return record


def aggregate(rows):
    return {"modules": len(rows), "modules_sha256": digest(sorted(row["module"] for row in rows)),
            "peak_rss_bytes": max(row["peak_rss_bytes"] for row in rows),
            **{k: sum(row[k] for row in rows)
               for k in ("declarations", "wall_ns", "system_ns", "user_ns", "exit_code")}}


def join(items):
    ordered = sorted(items, key=lambda r: r["part"])
    need(bool(ordered), "no Lean4Lean partitions")
    total = ordered[0].get("partition_count", PARTS)
    need(total in (2, 4) and [r["part"] for r in ordered] == list(range(total)), "incomplete Lean4Lean partitions")
    def common(part):
        return {k: v for k, v in part.items() if k not in ("part", "job", "host", "processes")}
    result = common(ordered[0])
    need(all(common(p) == result for p in ordered), "different checker, source or objects in partitions")
    need(result["kernel"] == "lean4lean" and result["scope"] == "per-module", "wrong checker mode")
    rows = [r for part in ordered for r in part["processes"]]
    result["result"] = aggregate(rows)
    result["partitions"] = [{k: p[k] for k in ("part", "job", "host", "processes")} for p in ordered]
    return result


def validate(record, graph):
    need(record["kernel"] == "lean4lean" and record["scope"] == "per-module", "invalid kernel scope")
    expected = {m["module"]: m["replay_commands"] for m in graph["tree"]["modules"]}
    parts = record["partitions"]
    total = record.get("partition_count", PARTS)
    need(total in (2, 4) and [p["part"] for p in parts] == list(range(total)) and
         len({p["job"] for p in parts}) == total, "incomplete or repeated kernel jobs")
    for p in parts:
        verify_rows(p["processes"], assignment(record["edition"], p["part"], total), expected)
    rows = [r for part in parts for r in part["processes"]]
    need(record["result"] == aggregate(rows), "incorrect process sum or memory maximum")


def run(target, binary, graph, record, out):
    modules = graph["tree"]["modules"]
    need(len(checker_groups(modules)) == len(modules), "overlapping module name prefixes")
    expected = {m["module"]: m["replay_commands"] for m in modules}
    record["scope"] = "per-module"
    total = int(os.environ.get("PROOFSPEED_PARTS", PARTS))
    need(total in (2, 4), "unknown number of module workers")
    record["partition_count"] = total
    parts = [int(os.environ["PROOFSPEED_PART"])] if "PROOFSPEED_PART" in os.environ else range(total)
    saved = []
    for part in parts:
        data = {**record, "part": part, "job": f"part-{part}",
                "host": {"system": platform.system(), "machine": platform.machine(),
                         "cpu_count": os.cpu_count()}, "processes": []}
        names = assignment(record["edition"], part, total)
        for i, name in enumerate(names):
            if total == 4 and i % 50 == 0 and "PROOFSPEED_PART" in os.environ:
                notice(f"progress.{i}", {"part": part, "completed": i, "next": name})
            try:
                output, cost = target.run("lean4lean", [binary, "--verbose", name])
                info = local_receipt(output, [name], expected[name])
            except Exception as exc:
                raise ValueError(f"module {name}, part {part}, position {i}: {exc}") from exc
            data["processes"].append({"module": name, "declarations": info["declarations"], **cost})
            if (i + 1) % 16 == 0:
                print("Checked", i+1, "of", len(names), "in part", part, flush=True)
                save(out / f"modules-{part}.json", data)
        verify_rows(data["processes"], names, expected)
        save(out / f"modules-{part}.json", data)
        saved.append(data)
    target.check_stable()
    if len(saved) == total:
        result = join(saved)
        validate(result, graph)
        save(out / "independent.json", result)
    else:
        for key, value in pages(saved[0]).items():
            notice(key, value)
