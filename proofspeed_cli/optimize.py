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
    rows = {r["name"]: r for r in profile["declarations"]}
    for name, row in rows.items():
        row["span"] = spans.get(name)
        row["owners"] = []
    # A tactic may put almost all its work into a generated helper. Attribute
    # only actual edges, never a guessed source location from a name alone.
    for owner in spans.keys() & rows.keys():
        pending = list(rows[owner]["local_dependencies"])
        seen = set()
        while pending:
            dep = pending.pop()
            if dep in seen:
                continue
            seen.add(dep)
            helper = rows[dep]
            if not helper["internal"] or helper["kind"] != "theorem" or dep in spans:
                continue
            helper["owners"].append(owner)
            pending.extend(helper["local_dependencies"])
    for row in rows.values():
        row["owners"].sort()
        row["owner_lines"] = [spans[k]["line"] for k in row["owners"]]
        if row["diagnostic"]:
            row["closure_allocations"] = row["diagnostic"]["allocations"]
    for row in rows.values():
        for owner in row["owners"]:
            rows[owner]["closure_allocations"] += row["diagnostic"]["allocations"]
    return profile


def lifting(body, head, hint):
    """Commute an operation with a quotient map, then use the representative law."""
    if not hint or any(not re.fullmatch(r"[\w'.]+", hint[k]) for k in ("injection", "law", "map")):
        return None
    # Restrict the template to an existing quotient-elimination proof. The
    # candidate gets its goal from the original signature. The signature
    # itself, including its binders, is never a replacement range.
    m = re.fullmatch(r"([\w']+)\.out_eq\s*▸\s*rfl", body.strip())
    if not m:
        m = re.fullmatch(r"by\s+obtain\s+⟨[\w']+⟩\s*:=\s*([\w']+)\s+rfl", body.strip())
    if not m or not head.rstrip().endswith(":="):
        return None
    var = m[1]
    goal = head.rstrip()[:-2].rpartition(":")[2].strip()
    if (goal.count("=") != 1 or not re.fullmatch(r"[\w'. ()=≫]+", goal) or
            "proofSpeedRep" in head or "--" in goal):
        return None
    term = f"(_root_.{hint['injection']} proofSpeedRep)"
    changed, count = re.subn(r"(?<![\w'.])" + re.escape(var) + r"(?![\w'])", term, goal)
    if not count:
        return None
    replacement = (f"by\n  obtain ⟨_, proofSpeedRep⟩ := {var}\n  change {changed}\n"
                   f"  repeat rewrite [_root_.{hint['map']}]\n"
                   f"  rewrite [_root_.{hint['law']}]\n  rfl")
    return "lift", replacement, f"use {hint['map']} to lift {hint['law']} from a representative"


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
        ext = d.get("extensionality")
        if (passes and "ext" in passes and ext and re.fullmatch(r"[\w'.]+", ext)
                and body.strip() in {"rfl", "by rfl", "by exact rfl"}
                and d["diagnostic"]["unfolds"] >= 10000):
            # Use the carrier found in the actual kernel type. The ext lemma
            # has to be in scope and all fields must be solved by the original
            # project's regular tactics. Never synthesize a new axiom or helper.
            term = (f"by apply _root_.{ext} <;> (try funext) <;> "
                    "(first | (simp <;> rfl) | rfl)")
            candidate = ("ext", term, f"prove fields separately with {ext} to avoid whole-value conversion")
        elif passes and "lift" in passes and d.get("lifting") and d["diagnostic"]["unfolds"] >= 10000:
            candidate = lifting(body, head, d["lifting"])
        elif previous:
            term = ("@_root_." + previous if m else
                    "by apply _root_." + previous + " <;> assumption")
            candidate = ("share", term,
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
    found.update(r["name"] for r in profile["declarations"] if names.intersection(r.get("owners", [])))
    while True:
        old = len(found)
        for d in profile["declarations"]:
            if any(n in found for n in d["local_dependencies"]):
                found.add(d["name"])
        if len(found) == old:
            return sorted(found)


def hinted(data, profile, hints):
    """Accept only whole terms for existing, user-named theorem bodies."""
    if not isinstance(hints, dict) or not hints:
        raise Rejected("hints", "expected a nonempty JSON object of theorem names to Lean terms")
    rows = {r["name"]: r for r in profile["declarations"]}
    edits = []
    for name, term in hints.items():
        row = rows.get(name)
        if (not row or not row.get("span") or row["kind"] != "theorem"
                or row["internal"] or row["private"]):
            raise Rejected("hints", f"not a supported public theorem body: {name}")
        if not isinstance(term, str) or not term.strip():
            raise Rejected("hints", f"missing proof term for {name}")
        if re.search(r"\b(?:sorry|admit|sorryAx|native_decide|ofReduceBool|trustCompiler|"
                     r"axiom|set_option|run_tac|unsafe|implemented_by|extern)\b", term):
            raise Rejected("hints", f"unsupported directive or trust shortcut in {name}")
        a, b = row["span"]["body_start"], row["span"]["body_end"]
        edits.append(Edit(name, a, b, term.strip(), "hint", "user-supplied proof term"))
    return edits


def check_hint_ranges(edits, profile):
    """Reject any hint that also parsed as another declaration or command."""
    spans = {r["name"]: r.get("span") for r in profile["declarations"]}
    delta = 0
    for edit in sorted(edits, key=lambda e: e.start):
        size = len(edit.replacement.encode())
        if edit.rule == "hint":
            span = spans.get(edit.name)
            if not span or (span["body_start"], span["body_end"]) != (
                    edit.start + delta, edit.start + delta + size):
                raise Rejected("hints", f"replacement for {edit.name} must be exactly one term")
        delta += size - (edit.end - edit.start)
