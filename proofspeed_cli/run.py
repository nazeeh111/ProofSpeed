"""One POSIX child per measurement. Never subtract successive peak RSS values."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any


class Rejected(Exception):
    """The build, proof contract or an independently run checker rejected input."""

    def __init__(self, stage: str, message: str, metrics: dict | None = None):
        super().__init__(f"{stage}: {message}")
        self.stage = stage
        self.detail = message
        self.metrics = metrics


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def save(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf8") as f:
        json.dump(obj, f, sort_keys=True, indent=2, ensure_ascii=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def read(path: Path):
    return json.loads(path.read_text(encoding="utf8"))


def measure(stage: str, argv: list, cwd: Path, env: dict, *,
            timeout: int, output: Path | None = None) -> tuple[str, dict]:
    """Return combined diagnostics and metrics, keeping large exports off the heap."""
    with tempfile.TemporaryFile(dir=cwd) as logs, (
        output.open("wb") if output else tempfile.TemporaryFile(dir=cwd)
    ) as out:
        start = time.monotonic_ns()
        try:
            proc = subprocess.Popen([str(a) for a in argv], cwd=cwd, env=env,
                                    stdin=subprocess.DEVNULL, stdout=out, stderr=logs,
                                    start_new_session=True)
        except OSError as exc:
            raise Rejected(stage, str(exc)) from exc
        expired = threading.Event()

        def interrupt():
            expired.set()
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

        timer = threading.Timer(timeout, interrupt)
        timer.daemon = True
        timer.start()
        try:
            _, status, usage = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(status)
        except BaseException:
            interrupt()
            proc.wait()
            raise
        finally:
            timer.cancel()
            timer.join()
        wall = time.monotonic_ns() - start
        metrics = dict(wall_ns=wall, user_ns=round(usage.ru_utime * 1e9),
                       system_ns=round(usage.ru_stime * 1e9),
                       peak_rss_bytes=usage.ru_maxrss * (1 if sys.platform == "darwin" else 1024),
                       exit_code=proc.returncode)
        logs.seek(0)
        err = logs.read().decode("utf8", "replace")
        text = ""
        if not output:
            out.seek(0)
            text = out.read().decode("utf8", "replace")
        if expired.is_set():
            raise Rejected(stage, f"timeout after {timeout}s", metrics)
        if proc.returncode:
            raise Rejected(stage, (text + err)[-2400:] or f"exit {proc.returncode}", metrics)
        if stage in {"lean4lean", "nanoda", "leanchecker", "search"}:
            text += err
        return text, metrics


def last_json(stage: str, text: str) -> dict:
    try:
        data = json.loads(text.strip().splitlines()[-1])
        if not isinstance(data, dict):
            raise ValueError()
        return data
    except (ValueError, IndexError) as exc:
        raise Rejected(stage, "missing structured result") from exc


def report_target(path: Path, kind: str):
    """Allow a new report or an earlier output of the same CLI command."""
    if path.is_symlink() or path.exists() and not path.is_file():
        raise Rejected("output", "report path must be a regular file")
    if path.exists():
        try:
            prior = read(path)
        except (ValueError, OSError):
            prior = None
        if not isinstance(prior, dict) or prior.get("proofspeed_report") != kind:
            raise Rejected("output", "refusing to replace an existing input or unrelated report")


def write_report(path: Path, kind: str, data):
    report_target(path, kind)
    save(path, {**data, "proofspeed_report": kind})
