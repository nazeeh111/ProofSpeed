from pathlib import Path
import unittest

from bench.whole import plan, TARGET, STATEMENTS, PIN
from bench.geometry.rebuild import recipe
from bench.geometry.archives import recorded, registered, validate_import, withheld
from proofspeed_cli.run import read, Rejected
from bench.corpus import closure
from bench.figure import figure


class PublicResults(unittest.TestCase):
    def test_partition(self):
        self.assertEqual(list(STATEMENTS), PIN["roots"])
        for edition in TARGET:
            modules, base, dependents = plan(edition)
            self.assertEqual(set(base) | set(dependents), closure(modules, "Main"))
            self.assertEqual(dependents[-1], "Main")
            self.assertEqual(dependents[0], TARGET[edition])
            reported = set()
            for name in base + dependents:
                self.assertTrue(set(modules[name]["imports"]) & modules.keys() <= reported)
                reported.add(name)

    def test_measured_recipes(self):
        for name in ["grh-compact-geometry", "grh-pullbacks", "grh-compact-pullbacks",
                     "grh-lift", "grh-compact-lift", "grh-compact-combined"]:
            _, doc, samples, terms = recipe(name)
            self.assertTrue(terms)
            self.assertTrue(doc["data"]["decision"]["accepted"])
            self.assertEqual(len(samples["candidate"]), 5 if name.endswith(("-combined", "-lift")) else 3)
        self.assertTrue(registered())

    def test_installed_packages(self):
        from bench.geometry.standalone import validate
        index = registered()
        for path in (Path(__file__).resolve().parents[1] / "results/install").glob("*.json"):
            record = read(path)
            info = index[path.stem + ".tar.gz"]
            validate(record, info)
            record["axiom_checks"].pop()
            with self.assertRaises(Rejected):
                validate(record, info)

    def test_final_guard(self):
        self.assertTrue({"grh-ext", "grh-compact-geometry"} <= set(withheld()))
        self.assertFalse(set(withheld()) & {r["package"] for r in registered().values()})
        self.assertIn("grh-compact-combined.tar.gz", registered())

    def test_grh_importer(self):
        from copy import deepcopy
        index = recorded()
        base = Path(__file__).resolve().parents[1] / "results/imports"
        for file in base.glob("*.json"):
            receipt = read(file)
            info = index[file.stem + ".tar.gz"]
            validate_import(info, receipt)
            for key in ("proof", "hash", "client", "incomplete"):
                bad = deepcopy(receipt)
                if key == "proof":
                    bad["downstream"]["contract"]["changed"] = ["changed"]
                elif key == "hash":
                    bad["export_sha256"] = "0" * 64
                elif key == "client":
                    bad["downstream"]["sha256"] = "0" * 64
                else:
                    bad["nanoda"] -= 1
                with self.assertRaises(Rejected):
                    validate_import(info, bad)

    def test_repeated_controls(self):
        from bench.rejections import validate
        paths = sorted((Path(__file__).resolve().parents[1] / "results/diagnostics").glob("*.json"))
        self.assertEqual([f.stem for f in paths], ["cantor", "landauer", "stones"])
        for f in paths:
            report = read(f)
            validate(report)
            for row in report["trials"].values():
                self.assertEqual(row["stage"], row["original_stage"])

    def test_release_figure_matches_receipt(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        self.assertEqual((docs / "replay.svg").read_text(), figure())
        self.assertEqual((docs / "geometry.svg").read_text(), figure(grh=True))
        self.assertEqual((docs / "automatic.svg").read_text(), figure(automatic=True))
