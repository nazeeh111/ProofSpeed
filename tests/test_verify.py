import gzip
from pathlib import Path
import tempfile
import unittest

from proofspeed_cli.run import Rejected
from proofspeed_cli.verify import check_map, write_export


class Verify(unittest.TestCase):
    def test_coverage_and_restoration(self):
        row = dict(name="target", kind="theorem", universes=["u"], type_hash="157", kernel_replayed=True)
        profile = {"declarations": [dict(row, local_dependencies=[], axioms=[])]}
        mapped = dict(row, output="target", changed=True, dependencies_before=[], dependencies_after=[],
                      axioms_before=["propext"], axioms_after=[])
        check_map([mapped], profile, {"target"}, False)
        for bad in [[], [mapped, mapped], [dict(mapped, kind="opaque")], [dict(mapped, changed=False)],
                    [dict(mapped, axioms_after=["propext"])], [dict(mapped, output="other")]]:
            with self.assertRaises(Rejected):
                check_map(bad, profile, {"target"}, False)
        profile["declarations"][0]["axioms"] = ["propext"]
        check_map([mapped], profile, set(), True)

    def test_export_is_exact_and_exclusive(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            folder = Path(tmp)
            original = folder / "file"
            original.write_bytes(b'{"example":1}\n')
            raw, packed = folder / "out.ndjson", folder / "out.ndjson.gz"
            write_export(original, raw)
            write_export(original, packed)
            self.assertEqual(raw.read_bytes(), original.read_bytes())
            self.assertEqual(gzip.decompress(packed.read_bytes()), original.read_bytes())
            with self.assertRaises(FileExistsError):
                write_export(packed, raw)
            self.assertEqual(raw.read_bytes(), original.read_bytes())
