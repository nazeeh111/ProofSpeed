"""Three fresh Lean4Lean pairs per local module on the same runner."""
from __future__ import annotations

import os
import platform
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.collect import digest
from bench.evidence import need
from bench.module_checks import FIELDS, aggregate, verify_rows
from bench.paired import process_guard, protocol
from bench.receipts import notice
from bench.whole import plan
from proofspeed_cli.check import tools
from proofspeed_cli.run import read, save, sha
from proofspeed_cli.tree import checker_groups, local_receipt

PARTS = 4
ROUNDS = 3
PAGE = 24
SIDES = ("original", "rewrite")


def names(edition, part):
    need(type(part) is int and 0 <= part < PARTS, "invalid checker worker")
    return sorted(plan(edition)[0])[part::PARTS]


def order(part, position, round_index):
    return SIDES if (part + position + round_index) % 2 == 0 else SIDES[::-1]


def totals(partitions):
    result = []
    for i in range(ROUNDS):
        for side in SIDES:
            samples = [r for p in partitions for row in p["rounds"][i] for r in row if r["side"] == side]
            result.append({"side": side, "round": i+1, **aggregate(samples)})
    return result


def validate(record, before, after):
    spec = protocol(before, after)
    need(record["protocol"] == spec and record["edition"] == spec["edition"] and
         record["recipe"] == spec["recipe"] and record["build_run"] == spec["rewrite"]["run"],
         "unrelated paired Lean4Lean builds")
    need(record["threads"] == 1 and record["page_cache"] == "uncontrolled" and
         re.fullmatch("[0-9a-f]{64}", record["binary_sha256"]), "invalid paired Lean4Lean setup")
    partitions = record["workers"]
    need([p["part"] for p in partitions] == list(range(PARTS)), "incomplete checker workers")
    counts = {side: {r["module"]: r["replay_commands"] for r in data["graph"]["tree"]["modules"]}
              for side, data in zip(SIDES, (before, after), strict=True)}
    for p in partitions:
        part = p["part"]
        expected = names(record["edition"], part)
        need(len(p["rounds"]) == ROUNDS, "incomplete checker rounds")
        for i, readings in enumerate(p["rounds"]):
            need(len(readings) == len(expected), "incomplete module list")
            for j, pair in enumerate(readings):
                need(tuple(r["side"] for r in pair) == order(part, j, i), "incorrect pairing order")
            for side in SIDES:
                check = [r for pair in readings for r in pair if r["side"] == side]
                verify_rows(check, expected, counts[side])
    need(record["checker_pairs"] == totals(partitions), "inconsistent paired checker totals")


def slowdowns(record):
    rows = record["checker_pairs"]
    if [(r["round"], r["side"]) for r in rows] != [(i+1, s) for i in range(ROUNDS) for s in SIDES]:
        return ["incomplete paired Lean4Lean checks"]
    issues = []
    for field, label, pct, floor in (("wall_ns", "sum of process times", 10, 5_000_000),
                                     ("peak_rss_bytes", "maximum peak RSS", 5, 1 << 20)):
        a, b = ([r[field] for r in rows if r["side"] == side] for side in SIDES)
        issues.extend(process_guard(a, b, "Lean4Lean " + label, pct, floor))
    return issues


def join(workers):
    parts = sorted(workers, key=lambda w: w["worker"]["part"])
    need([w["worker"]["part"] for w in parts] == list(range(PARTS)), "wrong checker worker set")
    common = [{k: v for k, v in w.items() if k != "worker"} for w in parts]
    need(all(row == common[0] for row in common), "checker, build or experiment drift across workers")
    data = [w["worker"] for w in parts]
    return {**common[0], "workers": data, "checker_pairs": totals(data)}


def pages(record):
    """Compact the ordered numeric readings for transport. Recheck their exact digest on receipt."""
    worker = record["worker"]
    header = {**record, "worker": {k: v for k, v in worker.items() if k != "rounds"}}
    yield "checker-pairs", {"record": header, "digest": digest(record)}
    for i, rows in enumerate(worker["rounds"]):
        for start in range(0, len(rows), PAGE):
            yield f"round.{i}.{start//PAGE}", [[[r[k] for k in FIELDS] for r in pair]
                                               for pair in rows[start:start+PAGE]]


def restore(messages):
    doc = messages["checker-pairs"]
    header = doc["record"]
    part = header["worker"]["part"]
    expected = names(header["edition"], part)
    data = []
    for i in range(ROUNDS):
        readings = [pair for start in range(0, len(expected), PAGE)
                    for pair in messages[f"round.{i}.{start // PAGE}"]]
        data.append([[{"module": name, "side": side, **dict(zip(FIELDS, values, strict=True))}
                      for side, values in zip(order(part, j, i), pair, strict=True)]
                     for j, (name, pair) in enumerate(zip(expected, readings, strict=True))])
    record = {**header, "worker": {**header["worker"], "rounds": data}}
    need(digest(record) == doc["digest"], "changed module pair measurements")
    return record


def run(out, record, targets, before, after):
    binaries = {side: tools(target, ["lean4lean"])["lean4lean"] for side, target in targets.items()}
    hashes = {sha(path) for path in binaries.values()}
    need(len(hashes) == 1, "different checker binaries")
    record.update(binary_sha256=hashes.pop(), threads=1, page_cache="uncontrolled")
    expected = {}
    for side, data in zip(SIDES, (before, after), strict=True):
        rows = data["graph"]["tree"]["modules"]
        need(len(checker_groups(rows)) == len(rows), "overlapping module prefixes")
        expected[side] = {r["module"]: r["replay_commands"] for r in rows}
    parts = [int(os.environ["PROOFSPEED_PART"])] if "PROOFSPEED_PART" in os.environ else range(PARTS)
    results = []
    for part in parts:
        modules = names(record["edition"], part)
        worker = {"part": part, "host": {"machine": platform.machine(), "cpu_count": os.cpu_count(),
                                         "system": platform.system()}, "rounds": []}
        fragment = {**record, "worker": worker}
        for i in range(ROUNDS):
            readings = []
            worker["rounds"].append(readings)
            for j, name in enumerate(modules):
                pair = []
                for side in order(part, j, i):
                    text, cost = targets[side].run("lean4lean", [binaries[side], "--verbose", name])
                    scope = local_receipt(text, [name], expected[side][name])
                    pair.append({"module": name, "side": side, "declarations": scope["declarations"], **cost})
                readings.append(pair)
                if (j+1) % 16 == 0 or j+1 == len(modules):
                    print("Part", part, "round", i+1, "checked", j+1, "of", len(modules), flush=True)
                    save(out / f"checks-{part}.json", fragment)
        results.append(fragment)
    if len(results) == PARTS:
        merged = join(results)
        validate(merged, before, after)
        save(out / "checker-pairs.json", merged)


if __name__ == "__main__":
    data = read(Path(sys.argv[1]) / ("checks-" + os.environ["PROOFSPEED_PART"] + ".json"))
    for number, (label, packet) in enumerate(pages(data)):
        if number % 3 == int(sys.argv[2]):
            notice(label, packet)
