import unittest

from bench.checker_scan import field, progress


class ScanTests(unittest.TestCase):
    def test_kernel_status(self):
        status = "VmHWM:\t  442 kB\nVmRSS:\t  427 kB\nVmSwap:\t    12 kB\n"
        self.assertEqual(field(status, "VmHWM"), 442 * 1024)
        self.assertEqual(field(status, "VmSwap"), 12 * 1024)
        self.assertEqual(field(status, "MemAvailable"), 0)

    def test_full_declaration_name(self):
        log = "adding thmDecl First\nadding thmDecl Foo.β\nextra diagnostic\n"
        self.assertEqual(progress(log), {"logged_additions": 2, "last_logged_addition": "thmDecl Foo.β"})
        self.assertIsNone(progress("")["last_logged_addition"])

    def test_scan_provenance_and_stop(self):
        from bench.cases import ROOT
        from bench.scan_receipts import validate
        from proofspeed_cli.run import Rejected, read

        rows = read(ROOT / "results/checker-scans/48984724369.json")
        validate(rows)
        with self.assertRaises(Rejected):
            validate({**rows, "checker-scan": {**rows["checker-scan"], "build_run": "1"}})
        with self.assertRaises(Rejected):
            validate({**rows, "stop.84": {**rows["stop.84"], "module": "Other"}})
        with self.assertRaises(Rejected):
            validate({**rows, "stop.84": {**rows["stop.84"], "sampled_rss_bytes": 16}})
        with self.assertRaises(Rejected):
            validate({"checker-scan": rows["checker-scan"]})
