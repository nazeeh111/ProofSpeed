"""A GitHub-readable comparison, drawn from the same medians as the release report."""
from pathlib import Path
import sys
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.report import BASE, ROOT, geometry, measure, normal


def figure(*, grh=False, automatic=False):
    if automatic:
        record = next(r for r in geometry() if r["record"].endswith("/grh-lift.json"))
        heading, title = "GRH · automatic pullback proofs", "Readable GRH, field and quotient laws"
        unit, scale = "s", 1e9
    elif grh:
        record = next(r for r in geometry() if r["record"].endswith("/grh-compact-combined.json"))
        heading, title = "Compact GRH · ProjectiveSpace", "Compact GRH, five supplied proofs"
        unit, scale = "s", 1e9
    else:
        record = next(normal(BASE / "recheck/proofspeed-raft.json"))
        heading, title = "Raft · log continuity", "Raft log continuity"
        unit, scale = "ms", 1e6
    runs = len(record["A"]["kernel"])
    assert record["status"] == "Accepted" and len(record["B"]["kernel"]) == runs
    parts = ['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1088 356" role="img" aria-labelledby="title desc">
<title id="title">TITLE_TEXT</title>
<desc id="desc">Median kernel, whole process and independent replay times, normalized per row to the original.</desc>
<style>
text{font-family:Arial,Helvetica,sans-serif;fill:#17191c;font-size:20px}
.head{font-size:23px;font-weight:600}.quiet{fill:#515761;font-size:17px}
.number{font:20px ui-monospace,Consolas,monospace;text-anchor:end}
.pad{fill:#f7f8fa}.original{fill:#6b7381}.trial{fill:#1d5fbf}.ink{fill:#15181c}
.divider{stroke:#d8dde3;stroke-width:1}
@media(prefers-color-scheme:dark){text,.ink{fill:#f1f3f6}.quiet{fill:#c4cbd5}.pad{fill:#181b20}.trial{fill:#85b8ff}.original{fill:#969da7}.divider{stroke:#41454b}}
</style>
<rect width="1088" height="356" rx="12" class="pad"/>
<path class="ink" d="M28 23h4v7h27v4H32v5h16v4H32v7h-4z"/>''']
    parts[0] = parts[0].replace("TITLE_TEXT", escape(f"{title}, measured on Lean {record['version']}"))
    parts += [f'<text x="72" y="44" class="head">{escape(heading)}</text>',
              f'<text x="1056" y="43" text-anchor="end" class="quiet">Lean {record["version"]} on Linux · {runs} fresh pairs · median time</text>',
              '<path d="M28 66 H1060" class="divider"/>',
              '<text x="28" y="97" class="quiet">Check</text>',
              '<text x="263" y="97" class="quiet">Time relative to original</text>']
    for x, label in [(743, "Original"), (911, "Rewrite"), (1056, "Change")]:
        parts.append(f'<text x="{x}" y="97" class="quiet" text-anchor="end">{label}</text>')
    for i, (key, label) in enumerate([("kernel", "Lean kernel"), ("lean", "Full Lean process"),
                                      ("lean4lean", "Lean4Lean"), ("nanoda", "Nanoda")]):
        y = 136 + 48 * i
        a, b = [measure(record[k][key]) / scale for k in "AB"]
        assert 0 < b <= a
        parts.append(f'<text x="28" y="{y}">{escape(label)}</text>')
        parts.append(f'<rect x="263" y="{y-15}" width="306" height="5" class="original"/>')
        parts.append(f'<rect x="263" y="{y-5}" width="{306*b/a:.3f}" height="5" class="trial"/>')
        for x, n in [(743, f"{a:.2f} {unit}"), (911, f"{b:.2f} {unit}"), (1056, f"−{(1-b/a)*100:.1f}%")]:
            parts.append(f'<text x="{x}" y="{y}" class="number">{n}</text>')
    parts += ['<path d="M28 304 H1060" class="divider"/>',
              '<text x="28" y="336" class="quiet">Kernel replay is part of the Lean process. The two independent checkers run separately.</text>',
              '</svg>']
    return "\n".join(parts) + "\n"


if __name__ == "__main__":
    (ROOT / "docs/replay.svg").write_text(figure())
    (ROOT / "docs/geometry.svg").write_text(figure(grh=True))
    (ROOT / "docs/automatic.svg").write_text(figure(automatic=True))
