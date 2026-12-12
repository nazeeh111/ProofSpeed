"""Recheck batches of rewrites, retaining the original for a failing closure."""
from __future__ import annotations

from .optimize import affected, apply
from .run import Rejected


def isolate(edits, test, attempts=12):
    """Try a group, then bisect only on failure. Always retest the union.

    Every returned result belongs to the exact list of edits returned alongside
    it. The bound controls search cost, never the strength of a check.
    """
    selected = []
    result = None
    failures = []
    pending = [list(edits)]
    trials = 0
    while pending:
        group = pending.pop()
        if trials >= attempts:
            failures.extend({"name": e.name, "start": e.start, "reason": "search limit"} for e in group)
            continue
        trials += 1
        trial = selected + group
        try:
            new = test(trial, trials)
        except Rejected as exc:
            if exc.stage not in {"compile", "contract"}:
                raise
            if len(group) == 1:
                failures.append({"name": group[0].name, "start": group[0].start, "reason": exc.stage})
            else:
                half = len(group) // 2
                pending.extend([group[half:], group[:half]])
        else:
            selected, result = trial, new
    return selected, result, {"rejected": failures, "attempts": trials}


def plan(project, data, original, profile, edits, run):
    def test(batch, index):
        candidate = apply(data, batch)
        built = project.compile(candidate, run / f"candidate-{index}")
        contract = project.compare(original, built)
        if not contract["changed"]:
            raise Rejected("contract", "identical elaborated proofs")
        touched = affected(profile, {e.name for e in batch})
        if not set(contract["changed"]).issubset(touched):
            raise Rejected("contract", "unrelated proof changed")
        return built, contract, touched

    return isolate(edits, test)
