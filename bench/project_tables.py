"""Generate the project-level result ledger from validated, linked receipts."""
from __future__ import annotations

from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.cases import ROOT
from bench.projects import project_runs, source_size
from bench.whole import STATEMENTS, TARGET


def link(record, name=None):
    run = record["source_run"]
    return f"[{name or run}](../results/downstream/{run}.json)"


def display(cost):
    if not cost:
        return "—"
    return f"{cost['wall_ns']/1e9:,.2f} s · {cost['peak_rss_bytes']/2**20:,.0f} MiB"


def title(parts):
    item = parts["build"]
    variant = "Readable" if item["edition"] == "grh" else "Compact"
    case = item["recipe"].rsplit("-", 1)[-1]
    return f"{variant} · {case}"


def render():
    runs = project_runs()
    trials = sorted(runs.values(), key=lambda p: (p["build"]["edition"],
                    p["build"]["recipe"] != "original", p["build"]["recipe"]))
    text = ["""# Complete GRH builds

Each row refers to a separately built version of the pinned project. Follow
the links to the process readings and the per-module replay data. A dash
means no verified reading for that scope. These are **single observations on
separate runners**. The [module trials](grh.md) provide paired performance
decisions. The full builds test integration and show where time goes.

## Build coverage

The two editions start at the same upstream commit. Within an edition,
each alternative reuses only the checkpoint before the edited module and
all its transitive importers. The remaining files are built through
`Main`. A new Lean file imports it, checks all five proof terms against
their named propositions and prints their axioms. Each source link below
identifies its build and parent checkpoint.

| Build | Local modules | Reused | Newly built | Physical lines | Axioms across the five roots |
| --- | ---: | ---: | ---: | ---: | --- |"""]
    for item in trials:
        state = item["build"]
        n = state.get("resumed", 0)
        axioms = sorted({a for used in state["main"]["axioms"].values() for a in used})
        text.append(f"| {link(state, title(item))} | {state['built']} | {n} | {state['built'] - n} | "
                    f"{source_size(state)['lines']:,} | {', '.join(axioms) or 'none'} |")

    text.append("""
## Interface comparison

The [comparator](../bench/interfaces.py) opens both compiled versions of
each local module, compares its public and complete tables and inventories
changed theorem values. For each affected module it replays both versions
against the original parents with the per-declaration axiom check. See
[the contract](contract.md#comparing-complete-builds) for the scope.

| Comparison | Modules compared | Declarations | Changed proofs | Modules with changed proof bodies |
| --- | ---: | ---: | ---: | --- |""")
    for item in trials:
        if "interfaces" not in item:
            continue
        receipt = item["interfaces"]
        obj = receipt["interfaces"]
        total = sum(len(entry["changed"]) for entry in obj["changes"].values())
        text.append(f"| {link(receipt, title(item))} | {len(obj['counts'])} | {obj['checked']:,} | "
                    f"{total} | {', '.join(obj['changes'])} |")
    text.append("""
## Fresh processes

Each process starts with a built project. The Lean graph probe reads local
objects, loads external imports once and replays every local module, then
audits dependencies. The kernel column sums only the replay calls within
that process. Its process column includes the additional work. Lean4Lean
checks the local modules separately against their imports in one invocation.
A matching count of declaration additions and a complete list of module
names are required.

Local counts include independently compiled copies of the same theorem.
The copies column counts additional stock kernel checks in a throwaway
environment. These are already included in the kernel time.

| Build | Local entries | Copies | Lean kernel | Lean graph process | Lean4Lean process |
| --- | ---: | ---: | ---: | ---: | ---: |""")
    for item in trials:
        if "graph" not in item:
            continue
        record = item["graph"]
        graph = record["tree"]
        l4l = item.get("lean4lean")
        independent = link(l4l, display(l4l["result"])) if l4l else "—"
        text.append(f"| {link(record, title(item))} | {graph['count']:,} | {graph['rechecked_duplicates']:,} | "
                    f"{graph['kernel_ns']/1e9:,.2f} s | {display(record['process'])} | {independent} |")
    text.append("""
The next two processes work on all declarations required for the five
public results, including reachable dependencies in Mathlib. The checked
export must contain those roots, have only allowed axioms, and match
Nanoda's declaration count and printed axioms with zero printer errors.
The JSON includes the SHA-256 of the uncompressed export. The multi-gigabyte
files can be regenerated using [the reproduction steps](project-checks.md).

| Build | Export bytes | Export process | Nanoda declarations | Nanoda process |
| --- | ---: | ---: | ---: | ---: |""")
    for item in trials:
        if "nanoda" not in item:
            continue
        rec = item["nanoda"]
        export, nano = (rec["result"][key] for key in ["export", "nanoda"])
        text.append(f"| {link(rec, title(item))} | {export['bytes']:,} | {display(export)} | "
                    f"{nano['declarations']:,} | {display(nano)} |")

    text.append("""
## Which final results use the edits?

The probe follows actual references in local types and values from the
five named results, including generated helpers. Imported external modules
cannot depend on the local graph. An unchanged wrapper can still use a
rewritten theorem indirectly. Each list below gives the public results
whose closure includes the named proof. `All five` refers to the following
declarations.
""")
    for name in STATEMENTS:
        text.append(f"- `{name}`")
    for item in trials:
        if "graph" not in item or "interfaces" not in item:
            continue
        graph = item["graph"]["tree"]
        target = TARGET[item["build"]["edition"]]
        changed = item["interfaces"]["interfaces"]["changes"][target]["changed"]
        text += ["", "### " + title(item), ""]
        for name in sorted(changed):
            roots = graph["used_by"].get(name)
            status = "Not traced" if roots is None else ("All five" if set(roots) == set(STATEMENTS)
                     else ", ".join(f"`{n}`" for n in roots) if roots else "None of the five")
            text.append(f"- `{name}` — {status}")

    text.append("""
## Largest local kernel replay times

These are the five most expensive local modules in each recorded stock
replay of an unmodified edition. Time belongs to the whole module. Run
`proofspeed profile` on one of these names for source attribution. The
[reproduction guide](project-checks.md) explains how to obtain the inputs.
""")
    for item in trials:
        if "graph" not in item or item["build"]["recipe"] != "original":
            continue
        text += ["### " + title(item), "", "| Module | Time | Kernel allocations |",
                 "| --- | ---: | ---: |"]
        for row in sorted(item["graph"]["tree"]["modules"], key=lambda x: -x["kernel_ns"])[:5]:
            text.append(f"| `{row['module']}` | {row['kernel_ns']/1e9:.2f} s | "
                        f"{row['kernel_allocations']:,} |")
        text.append("")
    return "\n".join(text).rstrip() + "\n"


if __name__ == "__main__":
    (ROOT / "docs/projects.md").write_text(render())
