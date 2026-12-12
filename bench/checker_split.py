"""Run one high-memory module on a dedicated host for each original/rewrite pair."""
from __future__ import annotations

import os
import platform
from pathlib import Path

from bench.checker_pairs import PARTS, ROUNDS, names, order, totals
from bench.evidence import need
from bench.module_checks import FIELDS, verify_rows
from proofspeed_cli.run import Rejected, measure, save
from proofspeed_cli.tree import local_receipt

MODULE = "Lib.PadicComparison.Primitive.PeriodCoefficients"
LIMIT = 9600  # Two sequential invocations must fit in a single 355-minute job.


def position(edition):
    need(edition == "grh", "split schedule requires the readable edition")
    locations = [(p, j) for p in range(PARTS) for j, name in enumerate(names(edition, p)) if name == MODULE]
    need(len(locations) == 1, "no unique dedicated module")
    return locations[0]


def dedicated(out, record, targets, binaries, expected, slot):
    part, j = position(record["edition"])
    i = slot - PARTS
    need(0 <= i < ROUNDS, "unknown dedicated slot")
    status = Path("/proc/swaps").read_text().splitlines()[1:]
    host = {"system": platform.system(), "machine": platform.machine(), "cpu_count": os.cpu_count(),
            "swap_bytes": sum(int(r.split()[2]) * 1024 for r in status),
            "zram_bytes": sum(int(r.split()[2]) * 1024 for r in status if r.startswith("/dev/zram"))}
    pair = []
    for side in order(part, j, i):
        project = targets[side]
        row = {"side": side, "module": MODULE}
        # Record terminal failures of the actual checker. A setup failure,
        # lost worker or missing receipt cannot be interpreted as a rejection.
        try:
            log, cost = measure("lean4lean", [binaries[side], "--verbose", MODULE],
                                project.path, project.env, timeout=LIMIT)
        except Rejected as exc:
            if not exc.metrics:
                raise
            stop = "timeout" if exc.detail == f"timeout after {LIMIT}s" else "nonzero exit"
            row.update(stop=stop, **exc.metrics)
        else:
            row.update(cost)
            try:
                row["declarations"] = local_receipt(log, [MODULE], expected[side][MODULE])["declarations"]
            except Rejected:
                row["stop"] = "coverage mismatch"
        pair.append(row)
        print("Dedicated check", i+1, side, row.get("stop", "finished"), flush=True)
    worker = {"part": slot, "host": host, "pair": pair, "timeout_seconds": LIMIT}
    save(out / f"checks-{slot}.json", {**record, "worker": worker})


def check_dedicated(record, counts):
    part, j = position(record["edition"])
    need(record["dedicated_module"] == MODULE and MODULE not in record["protocol"]["focus"],
         "different dedicated module or changed proof")
    separate = record["dedicated_jobs"]
    need([w["part"] for w in separate] == list(range(PARTS, PARTS+ROUNDS)), "missing dedicated rounds")
    stopped = False
    for i, w in enumerate(separate):
        need(w["timeout_seconds"] == LIMIT and 0 <= w["host"]["zram_bytes"] <= w["host"]["swap_bytes"],
             "invalid dedicated environment")
        need(tuple(x["side"] for x in w["pair"]) == order(part, j, i), "incorrect dedicated pair order")
        for row in w["pair"]:
            if "stop" not in row:
                verify_rows([row], [MODULE], counts[row["side"]])
                continue
            stopped = True
            need(row["module"] == MODULE and "declarations" not in row and
                 all(type(row[k]) is int for k in FIELDS if k != "declarations") and
                 row["wall_ns"] > 0 and row["peak_rss_bytes"] > 0 and min(row["user_ns"], row["system_ns"]) >= 0,
                 "missing dedicated failure measurements")
            need((row["stop"] == "timeout" and row["wall_ns"] >= LIMIT*10**9 and row["exit_code"] != 0)
                 or (row["stop"] == "nonzero exit" and row["exit_code"] != 0)
                 or (row["stop"] == "coverage mismatch" and row["exit_code"] == 0), "invalid checker stop")
    need(stopped == ("checker_partial" in record), "incorrect dedicated check status")
    if not stopped:
        need(all(record["workers"][part]["rounds"][i][j] == w["pair"] for i, w in enumerate(separate)),
             "dedicated process readings differ from reported totals")


def assemble(common, workers):
    part, j = position(common["edition"])
    need(common["dedicated_module"] == MODULE and len(workers) == PARTS+ROUNDS,
         "incomplete dedicated schedule")
    regular, separate = workers[:PARTS], workers[PARTS:]
    failed = any("stop" in r for w in separate for r in w["pair"])
    if not failed:
        # Insert the exact pair at its original logical position. Keep the
        # host record for each dedicated job, and leave the inputs untouched.
        rounds = [rows[:j] + [w["pair"]] + rows[j:]
                  for rows, w in zip(regular[part]["rounds"], separate, strict=True)]
        regular[part] = {**regular[part], "rounds": rounds}
    key = "checker_partial" if failed else "checker_pairs"
    return {**common, "workers": regular, "dedicated_jobs": separate, key: totals(regular)}
