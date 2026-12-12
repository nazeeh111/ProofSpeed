from pathlib import Path
import unittest

from bench.whole import plan, TARGET, STATEMENTS, PIN
from bench.geometry.rebuild import recipe
from bench.geometry.archives import registered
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
        for name in ["grh-compact-geometry", "grh-pullbacks", "grh-compact-pullbacks"]:
            _, doc, samples, terms = recipe(name)
            self.assertTrue(terms)
            self.assertTrue(doc["data"]["decision"]["accepted"])
            self.assertEqual(len(samples["candidate"]), 3)
        self.assertTrue(registered())

    def test_release_figure_matches_receipt(self):
        self.assertEqual((Path(__file__).resolve().parents[1] / "docs/replay.svg").read_text(), figure())
