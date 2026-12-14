"""GitHub tables from the release receipts, with the same units and scopes as the CSV."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.costs import CASES_TO_READ, source_case, validate
from bench.report import GROUPS, PRETTY, ROOT, catalog, measure
from proofspeed_cli.run import read

ORDER = ["GRH", *(GROUPS[k] for k in ("held_out", "follow_up", "transfer", "development", "exploratory"))]


def display(value, scale):
    if value is None:
        return "—"
    if scale == 1:
        return f"{value:,.0f}"
    return f"{value/scale:,.2f}"


def paired(row, key, scale=1):
    a, b = (measure(row[k].get(key)) for k in "AB")
    if a is None and b is None:
        return "—"
    return f"{display(a, scale)} → {display(b, scale)}"


def records():
    rows = catalog()
    return sorted(rows, key=lambda x: (ORDER.index(x["group"]), x["case"]))


def link(row):
    suffix = " · [compact](../" + row["other"] + ")" if "other" in row else ""
    if row.get("same_host") or row.get("independent_pairs") or row.get("paired_modules"):
        return f"[{row['case']} · pairs](../{row['record']}) · [interfaces](../{row['second']})"
    if row.get("whole"):
        return (f"[{row['case']} · {row['left'].lower()}](../{row['record']})"
                f" · [{row['right'].lower()}](../{row['second']})")
    return f"[{row['case']}](../{row['record']}){suffix}"


def title(row):
    if row["method"] == "Upstream editions":
        return "Readable → compact"
    scope = f" ({row['partial_scope']})" if "partial_scope" in row else ""
    return row["revision"] + " · " + row["method"] + scope


def source_table():
    text = ["""## Source locations in the original trials

For each original module, the table links to the source of the theorem
or generated helper with the highest diagnostic allocation count. The
JSON gives the top five and the byte ranges of all proposed edits.
The rechecks ran outside the timing loop. Counts measure work, and the
most frequently unfolded constant need not be the most expensive one.

| Project | Theorems profiled | Proposals | Original location | Allocations | Unfolds | Most common reduction |
| --- | ---: | ---: | --- | ---: | ---: | --- |"""]
    for case, spec in CASES_TO_READ.items():
        path = f"results/source-costs/{case}.json"
        record = read(ROOT / path)
        validate(record, source_case(case))
        profile = record["profile"]
        top = profile["most_allocations"][0]
        name = top["name"].split("._proof_")[0].split(".")[-1]
        url = f"https://github.com/{spec['repo']}/blob/{spec['rev']}/{spec['source']}"
        if top["line"] is not None:
            url += f"#L{top['line']}"
            label = f"`{name}`" + (" helper" if top["helper"] else "") + f", line {top['line']}"
        else:
            label = f"`{top['name']}`, no recorded line"
        reduction = "—"
        if top["most_unfolded"]:
            constant, count = top["most_unfolded"][0]
            reduction = f"`{constant}` × {count:,}"
        text.append(f"| [{PRETTY[case]}](../{path}) | {profile['diagnosed']:,} | {len(profile['sites'])} | "
                    f"[{label}]({url}) | {top['allocations']:,} | {top['unfolds']:,} | {reduction} |")
    return text + ["", "[Interpret the original profiles](measurements.md#where-the-originals-spent-work).", ""]


def render():
    rows = records()
    text = ['''# Comparison index

Each project name links to the raw readings. Each paired cell shows the
reference → trial median. An em dash means the corresponding measurement is
unavailable. Observed upstream editions can have different roots. Checked
controls do not supply a release package. The [protocol](measurements.md)
explains the design, thresholds, failed attempts and limitations.

The first comparison of the three held-out projects is the primary result.
Rechecks, validation, extra tools and exploratory files have separate rows.
Each timed phase runs in its own process, except that kernel replay is
measured inside the Lean process. Timing components overlap.

## Coverage and decisions
''']
    for group in ORDER:
        if not any(r["group"] == group for r in rows):
            continue
        text.extend([f"### {group}", "",
                     "| Project | Run and method | Readings per side¹ | Changed bodies in trial | Outcome |",
                     "| --- | --- | ---: | ---: | --- |"])
        for row in rows:
            if row["group"] != group:
                continue
            key = ("lean4lean_files" if row.get("paired_modules") else
                   "nanoda" if row.get("independent_pairs") else "kernel")
            a, b = (len(row[x].get(key, [])) for x in "AB")
            n = f"{a} / {b}" if a != b else str(a) if a else "—"
            changed = (len(row["changes"]) if ("decl" in row["B"] or row.get("independent_pairs") or row.get("paired_modules")) and
                       row["method"] != "Upstream editions" else "—")
            reason = ". ".join(r[:1].upper() + r[1:] for r in row["reasons"])
            verdict = row["status"] + (". " + reason if reason else "")
            text.append(f"| {link(row)} | {title(row)} | {n} | {changed} | {verdict} |")
        text.append("")
    text.extend(["¹ Lean kernel samples, Nanoda processes or Lean4Lean rounds for the paired rows. A slash separates unequal counts.",
                 "A failed candidate can have no time even when source compilation was attempted.", ""])
    text.extend(source_table())
    rates = [
        ("Replay and export in milliseconds", 10**6,
         [("kernel", "Kernel"), ("lean", "Lean process"), ("export", "Export")]),
        ("Additional checkers in milliseconds", 10**6,
         [("lean4lean", "Lean4Lean"), ("nanoda", "Nanoda"), ("leanchecker", "Lean from export")]),
        ("Lean4Lean process sums in seconds", 10**9,
         [("lean4lean_files", "Reported modules"), ("lean4lean_changed", "Changed modules")]),
        ("Peak resident memory in MiB", 1 << 20,
         [("lean_rss", "Lean"), ("lean4lean_rss", "Lean4Lean"), ("lean4lean_files_rss", "Lean4Lean module maximum"),
          ("nanoda_rss", "Nanoda"),
          ("leanchecker_rss", "Lean from export"), ("export_rss", "Export")]),
        ("Source and theorem size", 1,
         [("lines", "Lines"), ("bytes", "Source bytes"), ("proofs", "Theorem nodes"), ("values", "All value nodes")]),
        ("Replay work", 1, [("alloc", "Kernel allocations"), ("unfolds", "Diagnostic unfolds"),
                             ("decl", "Local declarations")]),
        ("Loading and command processing in milliseconds", 10**6,
         [("load", "Frontend imports¹"), ("frontend", "Commands¹"), ("read", "Object read"),
          ("imports", "Replay imports")])]
    for desc, scale, fields in rates:
        text.extend([f"## {desc}", "", "| Project | Comparison | " + " | ".join(s for _, s in fields) + " |",
                     "| --- | --- |" + " ---: |" * len(fields)])
        for row in rows:
            if not any(k in row[x] for k, _ in fields for x in "AB"):
                continue
            text.append(f"| {link(row)} | {title(row)} | " +
                        " | ".join(paired(row, k, scale) for k, _ in fields) + " |")
        text.append("")
    text.append("¹ The frontend was profiled once per file, separately from fresh checker rounds.\n")
    return "\n".join(text)


if __name__ == "__main__":
    (ROOT / "docs/results.md").write_text(render())
