import gzip
from pathlib import Path
import tempfile
import unittest

from proofspeed_cli.run import Rejected
from proofspeed_cli.verify import check_map, write_export


class Verify(unittest.TestCase):
    def test_coverage_and_restoration(self):
        row = dict(name="target", kind="theorem", universes=["u"], type_hash="157", kernel_replayed=True)
        old = dict(row, local_dependencies=["aux"], axioms=["propext"], value_nodes=84,
                   owners=[], span={"line": 2})
        new = dict(row, local_dependencies=[], axioms=[], value_nodes=4, owners=[], span={"line": 3})
        original, profile = ({"declarations": [r]} for r in (old, new))
        mapped = dict(row, output="target", module="M", changed=True, owners=[], source=old["span"],
                      emitted_source=new["span"], dependencies_before=["aux"], dependencies_after=[],
                      original_nodes=84, emitted_nodes=4, axioms_before=["propext"], axioms_after=[])
        check_map([mapped], original, profile, {"target"}, False, "M")
        for bad in [[], [mapped, mapped], [dict(mapped, kind="opaque")], [dict(mapped, changed=False)],
                    [dict(mapped, changed=1)], [dict(mapped, dependencies_before=[])],
                    [dict(mapped, owners=["other"])], [dict(mapped, module="Other")],
                    [dict(mapped, original_nodes=83)], [dict(mapped, emitted_nodes=1)],
                    [dict(mapped, source=None)], [dict(mapped, emitted_source={"line": 2})],
                    [dict(mapped, axioms_before=["Quot.sound"])], [dict(mapped, axioms_after=["propext"])],
                    [dict(mapped, output="other")]]:
            with self.subTest(bad=bad), self.assertRaises(Rejected):
                check_map(bad, original, profile, {"target"}, False, "M")
        check_map([mapped], original, original, set(), True, "M")
        with self.assertRaises(Rejected):
            check_map([mapped], original, original, {"target"}, True, "M")
        with self.assertRaises(Rejected):
            check_map([mapped], original, profile, set(), True, "M")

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
