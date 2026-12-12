"""Find a checker invocation that interrupts a runner. Diagnostic results never approve a build."""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from bench.evidence import need
from bench.module_checks import assignment
from bench.receipts import notice
from proofspeed_cli.run import Rejected, save
from proofspeed_cli.tree import local_receipt

MAX_RSS = 10 * 2**30
SECONDS = 150
FOCUS_SECONDS = 8400


def field(status, name):
    match = re.search(rf"^{name}:\s+(\d+) kB$", status, re.M)
    return int(match[1]) * 1024 if match else 0


def progress(output):
    visible = re.findall(r"^adding ([^\r\n]+)", output, re.M)
    return {"last_logged_addition": visible[-1][:240] if visible else None,
            "logged_additions": len(visible)}


def observe(project, binary, module, count, directory, *, focus=False):
    start, maximum, swapped, stop = time.monotonic(), 0, 0, None
    command = [binary, "--verbose", module]
    if focus and shutil.which("stdbuf"):
        command = ["stdbuf", "-oL", *command]
    next_update = 120
    with tempfile.TemporaryFile(dir=directory) as log:
        with subprocess.Popen(command, cwd=project.path, env=project.env,
                              stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT) as process:
            status = Path("/proc", str(process.pid), "status")
            try:
                while process.poll() is None:
                    try:
                        stats = status.read_text()
                        maximum = max(maximum, field(stats, "VmRSS"), field(stats, "VmHWM"))
                        swapped = max(swapped, field(stats, "VmSwap"))
                    except (FileNotFoundError, ProcessLookupError):
                        pass
                    elapsed = time.monotonic() - start
                    if focus and next_update <= 3840 and elapsed >= next_update:
                        logged = os.pread(log.fileno(), 2**21, 0).decode("utf-8", "replace")
                        notice(f"memory.{next_update}", {"rss": maximum, "swap": swapped, **progress(logged)})
                        next_update *= 2
                    if not focus and maximum > MAX_RSS:
                        stop = "RSS limit"
                    elif elapsed > (FOCUS_SECONDS if focus else SECONDS):
                        stop = "timeout"
                    if stop:
                        break
                    try:
                        process.wait(timeout=0.25)
                    except subprocess.TimeoutExpired:
                        pass
            finally:
                if process.poll() is None:
                    process.kill()
                process.wait()
        log.seek(0)
        output = log.read().decode("utf-8", "replace")
    if process.returncode == 0 and not stop:
        try:
            local_receipt(output, [module], count)
        except (Rejected, ValueError):
            stop = "coverage mismatch"
    elif not stop:
        stop = "nonzero exit"
    return {"module": module, "stop": stop, "exit": process.returncode, **progress(output),
            "sampled_swap_bytes": swapped, "sampled_rss_bytes": maximum,
            "seconds": round(time.monotonic() - start, 2)}


def scan(target, binary, graph, record, out):
    need(Path("/proc/self/status").is_file(), "checker scan requires Linux process accounting")
    part = int(os.environ.get("PROOFSPEED_SCAN_PART", 2))
    modules = assignment(record["edition"], part, 4)
    focus = os.environ.get("PROOFSPEED_SCAN_MODULE")
    if focus:
        need(focus in modules, "module not in diagnostic partition")
        modules = [focus]
        mem = Path("/proc/meminfo").read_text()
        state = {k: field(mem, k) for k in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree")}
        state["zram_capacity"] = sum(int(r.split()[2])*1024 for r in Path("/proc/swaps").read_text().splitlines()
                                     if r.startswith("/dev/zram"))
        notice("memory", state)
    expected = {m["module"]: m["replay_commands"] for m in graph["tree"]["modules"]}
    failures, observed = [], []
    for index, name in enumerate(modules):
        item = observe(target, binary, name, expected[name], out, focus=bool(focus))
        observed.append(item)
        if focus:
            notice("focused-check", item)
        if item["stop"]:
            failures.append(item)
            if len(failures) <= 7:
                notice(f"stop.{index}", item)
        if (index+1) % 16 == 0:
            print("Scanned", index+1, "of", len(modules), flush=True)
    target.check_stable()
    summary = {**record, "scope": "diagnostic", "part": part, "invocations": len(modules),
               "max_rss_bytes": None if focus else MAX_RSS, "timeout_seconds": FOCUS_SECONDS if focus else SECONDS,
               "failed": len(failures), "focus": focus}
    save(out / "diagnostic.json", {**summary, "failures": failures, "observations": observed})
    notice("checker-scan", summary)
