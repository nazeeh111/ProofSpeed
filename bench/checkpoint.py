"""Authenticate GRH sources when a checked Lake object tree changes location.

Lake stores the producing machine's absolute path. This binding is only
for a validated checkpoint and a complete known source manifest. It never
changes trace bytes or reads a path taken from an artifact.
"""
from pathlib import Path

from bench.cases import ROOT
from bench.evidence import need
from proofspeed_cli.project import Project, module_path, options, safe_file
from proofspeed_cli.run import read, sha


def trace_hash(trace, relative, package_name):
    inputs = [item for item in trace.get("inputs", [])
              if isinstance(item, list) and item and isinstance(item[0], str)
              and item[0].endswith(".lean")]
    need(len(inputs) == 1 and len(inputs[0]) == 2, "ambiguous trace input")
    producer, checksum = inputs[0]
    source = Path(producer)
    suffix = (Path(package_name) / relative).parts
    need(".." not in source.parts and
         ((source.is_absolute() and source.parts[-len(suffix):] == suffix)
          or (not source.is_absolute() and source == relative)), "unexpected checkpoint source path")
    return checksum


class RestoredProject(Project):
    """Accept relocated objects only after SHA-256 and Lake input agreement."""

    def __init__(self, path, module, timeout, sources):
        super().__init__(path, module, timeout, build=False)
        self.bound = {}
        expected = {}
        for name, checksum in sources.items():
            rel = module_path(name)
            _, _, folder = options(self.lake, name)
            relative = folder / rel.with_suffix(".lean")
            source = safe_file(self.path, relative)
            trace = safe_file(self.path, Path(".lake/build/lib/lean") / rel.with_suffix(".trace"))
            need(sha(source) == checksum, f"wrong pinned source {name}")
            expected[relative.as_posix()] = trace_hash(read(trace), relative, self.path.name)
            self.bound[name] = (source, checksum)
        need(len(sources) == len(expected) and module in sources, "incomplete source binding")
        actual, _ = self.json("lake-inputs", [self.bin / "lean", "--run",
                                ROOT / "bench/TraceInputs.lean", *sorted(expected)])
        need(actual == expected, "Lake input hash mismatch in relocated build")

    def traced_source(self, module):
        need(module in self.bound, "unregistered checkpoint module")
        source, expected = self.bound[module]
        need(sha(source) == expected, f"source changed after checkpoint validation for {module}")
        return source
