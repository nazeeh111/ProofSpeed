"""Generate the project-level result ledger from validated, linked receipts."""
from __future__ import annotations

from pathlib import Path
import sys
from statistics import median
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.cases import ROOT
from bench.projects import checker_observation, inventory_source, project_runs, source_size
from bench.whole import PIN, STATEMENTS, TARGET
from bench.paired import allocations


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


def time_changes(a, b, metric):
    """Distinguish the change in medians from each individual paired ratio."""
    def pct(x, y):
        return f"{(y - x) * 100 / x:+.2f}%".replace("-", "−")
    x, y = ([metric(r) for r in rows] for rows in (a, b))
    return pct(median(x), median(y)), ", ".join(pct(m, n) for m, n in zip(x, y, strict=True))


def changes_table(labels, comparisons):
    first, second = labels
    output = ["", "Negative changes mean faster checks. The summary compares the two medians.",
              "The other columns show each pair’s change from its own original, in order.", "",
              f"| Comparison | {first} medians | {first} pairs | {second} medians | {second} pairs |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for link, left, right in comparisons:
        output.append(f"| {link} | {left[0]} | {left[1]} | {right[0]} | {right[1]} |")
    return output


def paired_tables(runs, trials):
    paired = [p for p in trials if "pairs" in p]
    if not paired:
        return []
    text = ["""
## Four pairs on the same host

Each row compares the original with one rewrite. Eight fresh, sequential
Lean processes alternated the leading version in each pair. The two versions
use their own fixed local objects and share the external package cache.
There was no discarded warm-up. The table shows medians. The last column
counts pairs with a lower whole-process time. Check the individual readings
before interpreting a difference of a few percent.

| Comparison | All local kernel calls | Kernel in changed modules | Lean process | Peak RSS | Faster processes |
| --- | ---: | ---: | ---: | ---: | ---: |"""]
    ratios = []
    for item in paired:
        entry = item["pairs"]
        a, b = ([row for row in entry["pairs"] if row["side"] == side]
                for side in ("original", "rewrite"))
        def pair(f, *, memory=False):
            scale = 2**20 if memory else 1e9
            unit = "MiB" if memory else "s"
            return " → ".join(f"{median(f(r) for r in rows)/scale:,.2f}" for rows in (a, b)) + " " + unit
        def wall(row):
            return row["process"]["wall_ns"]
        def focus(row):
            return sum(x["kernel_ns"] for x in row["focus"].values())
        faster = sum(wall(y) < wall(x) for x, y in zip(a, b, strict=True))
        text.append(f"| {link(entry, title(item))} | {pair(lambda r: r['kernel_ns'])} | {pair(focus)} | "
                    f"{pair(wall)} | {pair(lambda r: r['process']['peak_rss_bytes'], memory=True)} | "
                    f"{faster} / {len(a)} |")
        ratios.append((link(entry, title(item)), time_changes(a, b, lambda r: r["kernel_ns"]),
                       time_changes(a, b, wall)))
    text.extend(changes_table(("Kernel", "Process"), ratios))
    text.append("""
The changed-module time in the first table is a subtotal. It includes every module with a
changed proof body, as identified by the interface comparison before
these paired runs. The full graph also includes all other local modules.
Each process records the count of allocations for the entire graph and
a digest of every module's allocation count in replay order. This is a
follow-up experiment on selected proofs. It does not redetermine which
modules the compiler accepts. [Reproduction instructions](project-checks.md#alternate-two-complete-graphs-on-one-host).
""")
    for item in paired:
        before = runs[item["interfaces"]["reference_run"]]
        digests = {"original": allocations(before["graph"]["tree"]),
                   "rewrite": allocations(item["graph"]["tree"])}
        rows = item["pairs"]["pairs"]
        matching = sum(r["allocations_sha256"] == digests[r["side"]] for r in rows)
        text.append(f"- {title(item)}. Allocation counts matched the separate graph run in "
                    f"{matching} of {len(rows)} processes.")
    return text


def export_tables(trials):
    paired = [p for p in trials if "export_pairs" in p]
    if not paired:
        return []
    text = ["""
## Three independent checker pairs

Each row uses one runner and three fresh pairs. Original leads in pairs
one and three. Each version is exported anew and checked with single-threaded
Nanoda. The five-root declaration counts, axioms and uncompressed SHA-256
must match the separate reference for that build. We verify the digest
outside the process timers. The rows give median process times and median
peak RSS. These runs use different machines from the stock graph pairs.

| Comparison | Export seconds | Export MiB | Nanoda seconds | Nanoda MiB | Faster Nanoda checks |
| --- | ---: | ---: | ---: | ---: | ---: |"""]
    ratios = []
    for parts in paired:
        rec = parts["export_pairs"]
        a, b = ([row["result"] for row in rec["export_pairs"] if row["side"] == label]
                for label in ("original", "rewrite"))
        cells = []
        for phase in ("export", "nanoda"):
            for key, scale in (("wall_ns", 1e9), ("peak_rss_bytes", 2**20)):
                cells.append(" → ".join(f"{median(r[phase][key] for r in side)/scale:,.2f}" for side in (a, b)))
        n = sum(x["nanoda"]["wall_ns"] > y["nanoda"]["wall_ns"] for x, y in zip(a, b, strict=True))
        text.append(f"| {link(rec, title(parts))} | " + " | ".join(cells) + f" | {n} / {len(a)} |")
        ratios.append((link(rec, title(parts)), time_changes(a, b, lambda r: r["export"]["wall_ns"]),
                       time_changes(a, b, lambda r: r["nanoda"]["wall_ns"])))
    text.extend(changes_table(("Export", "Nanoda"), ratios))
    return text


def checker_tables(trials):
    ready = [p for p in trials if "checker_pairs" in p or "checker_partial" in p]
    if not ready:
        return []
    text = ["""
## Matched Lean4Lean checks

Each round includes a new process for every reported module on each side.
The two versions of one module ran consecutively on the same worker.
The table gives medians of three rounds. Each time is the sum of process durations, including startup and
reloading imports. The peak is the maximum RSS of a single process in a
round. For the changed-module subtotal we use the same eight modules as
the [stock comparison](#four-pairs-on-the-same-host). See the
[follow-up protocol](../bench/SPLIT.md#matched-lean4lean-follow-up-for-complete-packages).

| Comparison | Processes per round and side | Process sum | Changed modules | Largest peak RSS |
| --- | ---: | ---: | ---: | ---: |"""]
    ratios = []
    for parts in ready:
        record = parts.get("checker_pairs") or parts["checker_partial"]
        a, b = ([r["lean4lean_files"] for r in checker_observation(record, label)[1]]
                for label in ("original", "rewrite"))
        def pair(key, factor=1e9):
            return " → ".join(f"{median(r[key] for r in group)/factor:,.2f}" for group in (a, b))
        name = link(record, title(parts))
        if "checker_partial" in record:
            name += " (incomplete)"
        text.append(f"| {name} | {a[0]['modules']} | {pair('wall_ns')} s | {pair('changed_wall_ns')} s | "
                    f"{pair('peak_rss_bytes', 2**20)} MiB |")
        ratios.append((name, time_changes(a, b, lambda r: r["wall_ns"]),
                       time_changes(a, b, lambda r: r["changed_wall_ns"])))
    text.extend(changes_table(("Total", "Subtotal"), ratios))
    for parts in ready:
        record = parts.get("checker_pairs") or parts["checker_partial"]
        if "dedicated_jobs" not in record:
            continue
        text.extend(["", "### Separate workers for the high-memory module", "",
                     f"{link(record, title(parts))} assigned each round of `{record['dedicated_module']}` "
                     "to its own machine. Both versions ran on that machine in the scheduled order.", ""])
        if "checker_partial" in record:
            text.append("The sum excludes the entire module on both sides because at least one check stopped. "
                        "These partial results cannot approve a complete library.")
        else:
            text.append("All six checks finished. The sum and the peak above include this module.")
        text.extend(["", "| Round | Build | Result | Process time | Peak RSS |",
                     "| ---: | --- | --- | ---: | ---: |"])
        for i, job in enumerate(record["dedicated_jobs"], 1):
            for row in job["pair"]:
                outcome = row.get("stop", "Checked")
                text.append(f"| {i} | {row['side']} | {outcome} | {row['wall_ns']/1e9:,.2f} s | "
                            f"{row['peak_rss_bytes']/2**20:,.2f} MiB |")
    return text


def library_tables(runs, trials):
    from bench.fullcheck import selection
    ready = [p for p in trials if inventory_source(p)]
    if not ready:
        return []
    accepted, vetoes = selection(runs)
    text = ["""
## Declaration maps and complete libraries

The [archive builder](../bench/bundles.py) checks each module-qualified
entry, including generated names. The proof-node counts sum expression
objects within each theorem value, including internal helpers. Total value
nodes also include definitions and compiler-only entries. Repeated names
in sibling modules are counted separately. These measurements and physical
source lengths answer different questions. The
[map archive](project-checks.md#inspect-the-maps-without-building-lean)
contains these inventories independently of the source distribution.

| Comparison | Theorems | Original → trial proof nodes | Original → trial value nodes | Fewer axioms¹ | Full library |
| --- | ---: | ---: | ---: | ---: | --- |"""]
    for item in ready:
        rec, info = inventory_source(item)
        observed = info["counts"]
        outcome = "Module only"
        if "archive" in info:
            archive = info["archive"]
            install = f"../results/full-libraries/{rec['edition']}.json"
            outcome = f"[Checked]({install})" if archive in accepted else (
                "Withheld. " + ". ".join(vetoes[archive]["reasons"]) if archive in vetoes else "Pending")
        text.append(f"| {link(rec, title(item))} | {observed['theorems']:,} | "
                    f"{observed['original_theorem_nodes']:,} → {observed['theorem_nodes']:,} | "
                    f"{observed['original_value_nodes']:,} → {observed['value_nodes']:,} | "
                    f"{observed['axioms_removed']:,} | {outcome} |")
    text.append("""
¹ Count of local entries with a strict decrease in the transitive axiom
set. An increase fails the contract. Runtime-only entries have no axiom
claim. Each approved complete archive also requires a [cold installation,
new client and independent replay](project-checks.md#assemble-a-complete-lake-library)
and the stock, Nanoda, export and Lean4Lean [paired slowdown checks](../bench/SPLIT.md#complete-library-follow-up).
The separate module packages retain their own paired decisions.""")
    return text


def process_tables(trials):
    ready = [item for item in trials if "lean4lean_files" in item]
    if not ready:
        return []
    text = ["""
## A fresh Lean4Lean invocation for each local module

Each individual process had to report the exact module and declaration
count from the stock replay. The runners checked disjoint lists. The time
column adds process times across all runners, including repeated startup
and import costs. It does not measure elapsed time on a single machine.
The memory figure is the largest single-process peak. The totals include all
local declarations irrespective of five-root reachability. See
[how the partition works](project-checks.md#measure-fresh-processes).

| Build | Workers | Processes | Declarations added | Sum of process times | Largest peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: |"""]
    for item in ready:
        report = item["lean4lean_files"]
        row = report["result"]
        text.append(f"| {link(report, title(item))} | {len(report['partitions'])} | {row['modules']} | {row['declarations']:,} | "
                    f"{row['wall_ns']/1e9:,.2f} s | {row['peak_rss_bytes']/2**20:,.2f} MiB |")
    return text


def work_tables(runs, trials):
    ready = [p for p in trials if "graph" in p and "interfaces" in p
             and "graph" in runs[p["interfaces"]["reference_run"]]]
    if not ready:
        return []
    text = ["""
## How much work changed downstream?

These counters come from the single stock graph replays linked below.
Each cell shows the original and rewritten counts in millions of kernel
allocations. The three groups partition the graph. The first contains
the one module edited in source. The second contains unchanged files with
different compiled proofs. The last contains all other local modules.

| Build | Edited module | Changed importers | Other modules | Total |
| --- | ---: | ---: | ---: | ---: |"""]
    for parts in ready:
        before = runs[parts["interfaces"]["reference_run"]]
        changed = parts["interfaces"]["interfaces"]["changes"]
        module = TARGET[parts["build"]["edition"]]
        sides = [{r["module"]: r["kernel_allocations"] for r in obj["graph"]["tree"]["modules"]}
                 for obj in [before, parts]]
        groups = [{module}, set(changed) - {module}, sides[0].keys() - changed.keys(), set(sides[0])]
        cells = [" → ".join(f"{sum(side[n] for n in group)/1e6:,.2f}" for side in sides)
                 for group in groups]
        text.append(f"| {link(parts['graph'], title(parts))} | " + " | ".join(cells) + " |")
    text.append("""
### Changes by module

Each number is the difference in measured allocations, rewrite minus
original. A negative number means less replay work. The lists include
every module with a changed proof or allocation count, even if it regressed.
""")
    for parts in ready:
        before = runs[parts["interfaces"]["reference_run"]]
        names = parts["interfaces"]["interfaces"]["changes"]
        first, last = [{r["module"]: r["kernel_allocations"] for r in x["graph"]["tree"]["modules"]}
                       for x in (before, parts)]
        text += ["#### " + title(parts), "", "| Module | Changed proofs | Allocation change |",
                 "| --- | ---: | ---: |"]
        for m in sorted(first, key=lambda n: (-abs(last[n]-first[n]), n)):
            if first[m] != last[m] or m in names:
                n = len(names.get(m, {}).get("changed", []))
                text.append(f"| `{m}` | {n} | {last[m] - first[m]:+,} |")
        text.append("")
    return text


def diagnostic_tables(trials):
    ready = [p for p in trials if "effects" in p]
    if not ready:
        return []
    text = ["""
## Reductions in the affected proofs

We recompiled every module with a proof difference against its own
prebuilt imports and checked every declaration against the corresponding
stored build. The following diagnostic rechecks count unfolds outside
the timed runs. Their cost is separate from stock replay. Each source
link for an unchanged client points to the upstream declaration. A
link in the heading gives the raw diagnostics, including the four most
frequently unfolded constants and the references to the tracked laws.

A direct reference means the name occurs in the proof value. It can
occur in an implicit argument. Absence does not exclude an indirect
dependency. The rightmost column lists newly referenced tracked laws.
See [how to reproduce](project-checks.md#inspect-proof-changes-in-unedited-clients).
"""]
    for item in ready:
        record = item["effects"]
        effects = record["effects"]
        text += ["### " + link(record, title(item)), "", "| Changed proof | Value nodes | Unfolds | New direct references |",
                 "| --- | ---: | ---: | --- |"]
        rows = []
        for m in effects["original"]:
            a, b = (effects[side][m]["proofs"] for side in ("original", "rewrite"))
            for old, new in zip(a, b, strict=True):
                name = "`" + old["name"] + "`"
                if m != TARGET[record["edition"]] and old["line"]:
                    href = (f"https://github.com/lsernau/grh-lean/blob/{PIN['rev']}/{record['edition']}/"
                            f"src/{m.replace('.', '/')}.lean#L{old['line']}")
                    name = f"[{name}]({href})"
                refs = ", ".join(f"`{n}`" for n in sorted(set(new["direct"]) - set(old["direct"]))) or "—"
                row = (f"| {name} | {old['value_nodes']:,} → {new['value_nodes']:,} | "
                       f"{old['unfolds']:,} → {new['unfolds']:,} | {refs} |")
                rows.append((old["allocations"] - new["allocations"], row))
        text += [v for _, v in sorted(rows, reverse=True)]
        text.append("")
    return text


def render():
    runs = project_runs()
    trials = sorted(runs.values(), key=lambda p: (p["build"]["edition"],
                    p["build"]["recipe"] != "original", p["build"]["recipe"]))
    text = ["""# Complete GRH builds

Each row refers to a separately built version of the pinned project. Follow
the links to the process readings and the per-module replay data. A dash
means no verified reading for that scope. The [module trials](grh.md)
determine which rewrites pass the performance guard. These full builds
test integration and show where time goes.

- **Lift** uses the two automatic passes for structure fields and quotients.
- **Pullbacks** uses four supplied proofs.
- **Combined** uses the four supplied proofs and one coordinate proof.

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

| Comparison | Modules compared | Declarations | Changed proofs | Modules with changes |
| --- | ---: | ---: | ---: | ---: |""")
    for item in trials:
        if "interfaces" not in item:
            continue
        receipt = item["interfaces"]
        obj = receipt["interfaces"]
        total = sum(len(entry["changed"]) for entry in obj["changes"].values())
        text.append(f"| {link(receipt, title(item))} | {len(obj['counts'])} | {obj['checked']:,} | "
                    f"{total} | {len(obj['changes'])} |")
    text.extend(library_tables(runs, trials))
    text.extend(paired_tables(runs, trials))
    text.extend(export_tables(trials))
    text.extend(checker_tables(trials))
    text.append("""
## Single observations on separate runners

Each process starts with a built project. The Lean graph probe reads local
objects, loads external imports once and replays every local module, then
audits dependencies. The kernel column sums only the replay calls within
that process. Its process column includes the additional work.

The single-invocation Lean4Lean attempts ended before they reported a
complete list of modules and declaration additions. The dashes indicate
missing results. The [independent checks](project-checks.md#measure-fresh-processes)
also use a second protocol with one fresh invocation per module. The
process sums from that protocol are reported separately.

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

    text.extend(process_tables(trials))
    text.extend(work_tables(runs, trials))
    text.extend(diagnostic_tables(trials))
    text.append("""
## Which final results use the edits?

The probe follows actual references in local types and values from the
five named results, including generated helpers. Imported external modules
cannot depend on the local graph. An unchanged wrapper can still use a
rewritten theorem indirectly. Each list below gives the public results
whose closure includes the named proof. An arrow marks a change from the
original build to the rewrite. `All five` refers to the following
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
        original = runs[item["interfaces"]["reference_run"]].get("graph", {}).get("tree", {})
        def summary(obj, name):
            roots = obj.get("used_by", {}).get(name)
            if roots is None:
                return "Not traced"
            if set(roots) == set(STATEMENTS):
                return "All five"
            return ", ".join(f"`{n}`" for n in roots) if roots else "None of the five"
        for name in sorted(changed):
            left, right = summary(original, name), summary(graph, name)
            status = left if left == right else left + " → " + right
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
