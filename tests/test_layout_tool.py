import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bench.cases import CASES
from bench.compare import variant
from bench.golf import parser_rejection
from proofspeed_cli.run import Rejected, save, sha


class LayoutParser(unittest.TestCase):
    def test_no_candidate_is_inferred_from_an_input_error(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "test.lean"
            src.write_text("theorem example1 : True := True.intro")
            summary = root / "summary.tsv"
            summary.write_text("F\t0\t2\t7\t34:2: unexpected token\n")
            info = parser_rejection(summary, "arrangements", src)
            self.assertEqual(info["stripped_sha256"], sha(src))
            self.assertEqual(info["parser_errors"], 7)
            self.assertEqual(info["original"], CASES["arrangements"]["sha256"])
            self.assertNotIn("candidate", info)
            info["original"] = sha(src)
            save(root / "arrangements.json", info)
            meta = {}
            with patch.dict(os.environ, PROOFSPEED_GOLF=temp), self.assertRaises(Rejected) as err:
                variant(src.read_bytes(), None, None, None, "arrangements", "golf", root, None, meta)
            self.assertEqual(err.exception.stage, "layout_input")
            self.assertEqual(meta["layout"], info)
            for bad in ("", "F\t0\t12\t0\t\n", "F\t0\t0\t1\tharness exception: failure\n"):
                summary.write_text(bad)
                with self.assertRaises(ValueError):
                    parser_rejection(summary, "arrangements", src)
