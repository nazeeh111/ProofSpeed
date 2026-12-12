"""Small, inspectable proof-body transformations. All proposals are untrusted."""
from __future__ import annotations

from dataclasses import dataclass
import re

from .run import Rejected


@dataclass(frozen=True)
class Edit:
    name: str
    start: int
    end: int
    replacement: str
    rule: str
    reason: str


def apply(data: bytes, edits: list[Edit]):
    previous = len(data)
    for edit in sorted(edits, key=lambda e: -e.start):
        if not 0 <= edit.start < edit.end <= previous:
            raise Rejected("edit", "invalid or overlapping proof range")
        data = data[:edit.start] + edit.replacement.encode("utf8") + data[edit.end:]
        previous = edit.start
    return data


def annotate(profile: dict, source: dict):
    spans = {r["name"]: r for r in source["spans"]}
    for row in profile["declarations"]:
        row["span"] = spans.get(row["name"])
    return profile


def proposals(data: bytes, profile: dict, *, only=None, passes=None):
    """Use names, kernel type buckets and the frontend's exact UTF-8 ranges."""
    rows = [d for d in profile["declarations"] if d["kind"] == "theorem" and d.get("span")
            and not d["private"] and not d["internal"]]
    rows.sort(key=lambda r: r["span"]["start"])
    typed, equalities = {}, {}
    edits = []
    for d in rows:
        name, span = d["name"], d["span"]
        a, b = span["body_start"], span["body_end"]
        body = data[a:b].decode("utf8")
        head = data[span["start"]:a].decode("utf8")
        # Only simple, explicitly stated declarations in this pass. A name or
        # hash collision can at worst cause a candidate to fail elaboration.
        if not re.fullmatch(r"[\w'.]+", name):
            continue
        short = name.split(".")[-1]
        m = re.search(r"\b(?:theorem|lemma)\s+(?:[\w'.]+\.)?" + re.escape(short)
                      + r"\s*:\s*(.+?)\s*:=\s*$", head, re.S)
        target = " ".join(m[1].split()) if m else None
        reverse = None
        if target and target.count(" = ") == 1:
            lhs, rhs = target.split(" = ")
            reverse = rhs + " = " + lhs
        previous = typed.get(d["type_hash"])
        candidate = None
        if previous:
            candidate = ("share", "@_root_." + previous,
                         "reuse a preceding proof of the same kernel type")
        elif reverse in equalities:
            candidate = ("symmetry", "Eq.symm _root_." + equalities[reverse],
                         "reuse a preceding equality in the other direction")
        elif target:
            rule = compact(target, body)
            if rule:
                candidate = rule
        typed.setdefault(d["type_hash"], name)
        if reverse:
            equalities.setdefault(target, name)
        if candidate and (only is None or name in only):
            rule, replacement, reason = candidate
            if (not passes or rule in passes) and replacement != body:
                edits.append(Edit(name, a, b, replacement, rule, reason))
    return edits


def compact(target, body):
    """Known certificate families from core Lean. No evaluator is trusted."""
    number = r"([0-9][0-9_]*)"
    for pattern, term in [
        (rf"\(List\.range {number}\)\.length = \1", "List.length_range"),
        (rf"List\.length \(List\.range {number}\) = \1", "List.length_range"),
        (rf"Nat\.gcd {number} \1 = \1", "Nat.gcd_self _"),
    ]:
        if re.fullmatch(pattern, target) and term not in body:
            return ("lemma", term, "instantiate the library lemma without computing the data structure")
    # A reflected ground arithmetic comparison may require a large tactic proof
    # despite being cheap in the kernel's Nat primitives.
    if (re.fullmatch(r"[0-9 _+*/%^()=<>≤≥≠∧]+", target)
            and re.search(r"\b(omega|grind|norm_num|linarith|ring)\b", body)):
        return ("decide", "by decide", "use a kernel-checked decision proof for closed arithmetic")
    return None


def affected(profile: dict, names: set[str]):
    """Reverse dependency cone of an edit, including dependent definitions."""
    found = set(names)
    while True:
        old = len(found)
        for d in profile["declarations"]:
            if any(n in found for n in d["local_dependencies"]):
                found.add(d["name"])
        if len(found) == old:
            return sorted(found)
