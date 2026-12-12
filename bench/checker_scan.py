"""Find a checker invocation that interrupts a runner. Diagnostic results never approve a build."""
from __future__ import annotations

import os
from pathlib import Path
import re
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


def resident(status):
    match = re.search(r"^VmRSS:\s+(\d+) kB$", status, re.M)
    return int(match[1]) * 1024 if match else 0


def observe(project, binary, module, count, directory):
    start, maximum, stop = time.monotonic(), 0, None
    with tempfile.TemporaryFile(dir=directory) as log:
        with subprocess.Popen([binary, "--verbose", module], cwd=project.path, env=project.env,
                              stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT) as process:
            status = Path("/proc", str(process.pid), "status")
            try:
                while process.poll() is None:
                    try:
                        maximum = max(maximum, resident(status.read_text()))
                    except (FileNotFoundError, ProcessLookupError):
                        pass
                    if maximum > MAX_RSS:
                        stop = "RSS limit"
                    elif time.monotonic() - start > SECONDS:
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
    visible = re.findall(r"^adding (\S+)", output, re.M)
    return {"module": module, "stop": stop, "exit": process.returncode,
            "last_logged_addition": visible[-1][:200] if visible else None,
            "logged_additions": len(visible), "sampled_rss_bytes": maximum,
            "seconds": round(time.monotonic() - start, 2)}


def scan(target, binary, graph, record, out):
    need(Path("/proc/self/status").is_file(), "checker scan requires Linux process accounting")
    part = int(os.environ.get("PROOFSPEED_SCAN_PART", 2))
    modules = assignment(record["edition"], part, 4)
    expected = {m["module"]: m["replay_commands"] for m in graph["tree"]["modules"]}
    failures = []
    for index, name in enumerate(modules):
        item = observe(target, binary, name, expected[name], out)
        if item["stop"]:
            failures.append(item)
            if len(failures) <= 7:
                notice(f"stop.{index}", item)
        if (index+1) % 16 == 0:
            print("Scanned", index+1, "of", len(modules), flush=True)
    target.check_stable()
    summary = {**record, "scope": "diagnostic", "part": part, "invocations": len(modules),
               "max_rss_bytes": MAX_RSS, "timeout_seconds": SECONDS, "failed": len(failures)}
    save(out / "diagnostic.json", {**summary, "failures": failures})
    notice("checker-scan", summary)
