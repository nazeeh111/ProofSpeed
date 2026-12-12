"""Propose small certificates at expensive *parsed* tactic sites.

Instrumentation is used only in disposable discovery files. The actual candidate
is ordinary source, rebuilt from the original bytes and checked independently.
"""
from __future__ import annotations

from pathlib import Path
import re
from collections import defaultdict

from .optimize import Edit, apply
from .run import Rejected, digest


# Small applications are cheaper to replay than large arithmetic certificates on
# many simple goals. This fixed vocabulary does not depend on a benchmark name.
BASIC = ("assumption", "rfl")
NAT = (
    "exact Nat.zero_le _",
    "exact Nat.le_refl _",
    "exact Nat.le_succ _",
    "exact Nat.lt_succ_self _",
    "exact Nat.succ_pos _",
    "exact Nat.le_add_left _ _",
    "exact Nat.le_add_right _ _",
    "exact Nat.not_lt_zero _",
    "exact Nat.ne_of_lt (by assumption)",
    "exact Nat.ne_of_gt (by assumption)",
    "exact Nat.ne_of_gt (Nat.lt_succ_of_le (by assumption))",
    "exact Nat.le_of_lt (by assumption)",
    "exact Nat.succ_le_succ (by assumption)",
    "exact Nat.lt_succ_of_le (by assumption)",
    "exact Nat.add_sub_cancel _ _",
    "exact Nat.add_sub_cancel_left _ _",
    "exact Nat.add_comm _ _",
    "exact Nat.add_assoc _ _ _",
    "exact Nat.mul_comm _ _",
    "exact Nat.mul_assoc _ _ _",
    "exact Nat.sub_self _",
    "exact Nat.succ_inj.mp (by assumption)",
    "exact Nat.lt_of_succ_lt_succ (by assumption)",
)


# Omega first reduces the goal to False and then packages a proof in an
# auxiliary theorem. Preserve that boundary, including the helper's type.
CONTRADICTIONS = (
    "contradiction",
    "exact (Nat.ne_of_lt (by assumption)) (by assumption)",
    "exact (Nat.ne_of_gt (by assumption)) (by assumption)",
    "exact (Nat.ne_of_gt (Nat.lt_succ_of_le (by assumption))) (by assumption)",
    "exact (Nat.ne_of_lt (Nat.lt_succ_of_le (by assumption))) (by assumption)",
    "exact (Nat.not_lt_of_ge (by assumption)) (by assumption)",
    "exact (Nat.not_le_of_gt (by assumption)) (by assumption)",
    "exact (Nat.not_lt_zero _) (by assumption)",
    "apply_assumption",
    "apply_assumption <;> assumption",
    "apply_assumption <;> rfl",
    *("apply_assumption <;> " + t for t in NAT[:16]),
)


def choices(tactic):
    if tactic == "omega":
        return tuple("(false_or_by_contra; as_aux_lemma => " + t + ")" for t in CONTRADICTIONS)
    if tactic in {"linarith", "nlinarith", "grind", "ring", "positivity"}:
        return BASIC + NAT + ("contradiction", "subst_vars <;> rfl")
    if tactic in {"simp", "simp_all", "aesop", "rw", "norm_num", "decide"}:
        return BASIC
    return ()


def sites(source: bytes, profile: dict, exclude=(), only=None, limit=24):
    found = []
    for d in profile["declarations"]:
        span = d.get("span")
        if (not span or d["kind"] != "theorem" or d["private"] or d["internal"]
                or d["name"] in exclude or (only is not None and d["name"] not in only)):
            continue
        cost = d.get("closure_allocations", d["diagnostic"]["allocations"])
        for t in span.get("tactics", []):
            a, b = t["start"], t["end"]
            if not span["body_start"] <= a < b <= span["body_end"]:
                continue
            old = source[a:b].decode()
            if b - a > 240 or "\n" in old or "--" in old or "/-" in old:
                continue
            if old != t["tactic"] and not old.startswith(t["tactic"] + " "):
                continue
            # Only replace a final tactic or a self-contained arithmetic solver.
            if b != span["body_end"] and old not in {"omega", "ring", "linarith", "nlinarith"}:
                continue
            if cost >= 500 and choices(t["tactic"]):
                found.append((cost, d["name"], a, b, t["tactic"], old))
    return sorted(found, key=lambda x: (-x[0], x[2]))[:limit]


def identify(log, marker):
    """Trace is emitted for each attempted branch, including failed trials.

    The last attempted branch wins in a successful, single-goal trial. Multi-goal
    trials still have to succeed after the markers and fallback are discarded.
    """
    observed = defaultdict(list)
    for i, j in re.findall(re.escape(marker) + r"(\d+)_(\d+)\b", log):
        observed[int(i)].append(int(j))
    return {i: trials[-1] for i, trials in observed.items()}


def discover(project, source, path, edits, marker, limit=7):
    """Isolate failed instrumentation without changing proof or checker options.

    Failed groups contribute no winners. A timeout or signal stops retries.
    The trial log is diagnostic only, never an acceptance receipt.
    """
    pending = [edits]
    winners, costs = {}, []
    checked = 0
    while pending and len(costs) < limit:
        group = pending.pop(0)
        directory = path / str(len(costs))
        file = directory / project.rel.with_suffix(".lean")
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(apply(source, group))
        try:
            log, cost = project.run("search", [project.bin / "lean", "-j1", *project.flags,
                                *["-D" + arg for arg in project.args], "-R", directory, file])
        except Rejected as exc:
            if exc.stage != "search":
                raise
            costs.append(exc.metrics)
            if not exc.metrics or exc.metrics.get("exit_code") != 1:
                break
            if len(group) > 1:
                half = len(group) // 2
                pending.extend([group[:half], group[half:]])
            continue
        costs.append(cost)
        checked += len(group)
        winners.update(identify(log, marker))
    metrics = {"sites": len(edits), "completed_sites": checked}
    if len(costs) == 1:
        metrics["process"] = costs[0]
    else:
        metrics["attempts"] = costs
    if checked < len(edits):
        metrics["failure"] = "search" if checked == 0 else "partial_search"
    return winners, metrics


def search(project, source, profile, path: Path, exclude=(), only=None):
    targets = sites(source, profile, exclude, only)
    if not targets:
        return [], {"sites": 0}
    marker = "PS" + digest(source)[:12] + "_"
    edits = []
    for i, (_, name, a, b, tactic, old) in enumerate(targets):
        tries = choices(tactic)
        discovery = [term.replace("; as_aux_lemma => ", "; ") for term in tries]
        branches = [f'(trace "{marker}{i}_{j}"; solve | {action})'
                    for j, action in enumerate(discovery)]
        branches.append(f'(trace "{marker}{i}_{len(tries)}"; {old})')
        edits.append(Edit(name, a, b, "(first | " + " | ".join(branches) + ")", "trial", ""))
    winners, metrics = discover(project, source, path, edits, marker)
    small = []
    for i, (weight, name, a, b, tactic, old) in enumerate(targets):
        tries = choices(tactic)
        j = winners.get(i, len(tries))
        if j < len(tries) and tries[j] != old:
            term = tries[j]
            indent = source[source.rfind(b"\n", 0, a) + 1:a]
            if tactic == "omega" and not indent.strip():
                term = term[1:-1].replace("; as_aux_lemma", "\n" + indent.decode() + "as_aux_lemma")
            small.append(Edit(name, a, b, term, "certificate",
                         f"replace {tactic} with a direct proof ({weight} diagnostic allocations in {name})"))
    metrics["matches"] = len(small)
    return small, metrics
