"""Cross-check both offline formats independently of the report writer."""
import csv
from html.parser import HTMLParser
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
import unittest

from bench.cases import ROOT


class ReportMarkup(HTMLParser):
    """Check the report's own explicitly closed markup and standalone controls."""

    def __init__(self):
        super().__init__()
        self.stack = []
        self.ids = set()
        self.selects = []
        self.tabs = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if "src" in attributes or tag in {"iframe", "link", "object", "embed"}:
            raise ValueError("external resource in the offline report")
        if "id" in attributes:
            if attributes["id"] in self.ids:
                raise ValueError("duplicate report ID")
            self.ids.add(attributes["id"])
        if tag == "select":
            if "label" not in self.stack:
                raise ValueError("unlabelled report selector")
            self.selects.append(attributes["id"])
        if "data-view" in attributes:
            self.tabs.append(attributes["data-view"])
        if tag not in {"br", "meta", "hr"}:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag:
            raise ValueError(f"unexpected closing tag {tag}")


class OfflineReport(unittest.TestCase):
    def test_csv_reproduces_every_series_in_the_offline_report(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            subprocess.run([sys.executable, "-I", "bench/report.py", "--out", out],
                           cwd=ROOT, check=True, stdout=subprocess.PIPE)
            html = (out / "ProofSpeed.html").read_text(encoding="utf8")
            with (out / "measurements.csv").open(encoding="utf8", newline="") as f:
                rows = list(csv.DictReader(f))
        markup = ReportMarkup()
        markup.feed(html)
        markup.close()
        self.assertEqual(markup.stack, [])
        self.assertEqual(markup.selects, ["project", "run", "method"])
        self.assertEqual(markup.tabs, ["time", "memory", "size"])
        data, _ = json.JSONDecoder().raw_decode(html.split("const {records,fields}=", 1)[1])
        records = {(d["case"], d["revision"], d["method"]): d for d in data["records"]}
        self.assertEqual(len(records), len(data["records"]))
        self.assertTrue(records)
        expected = {(k, m) for k, d in records.items() for m in data["fields"]
                    if d["A"].get(m) or d["B"].get(m)}
        self.assertEqual({k for k, _ in expected}, set(records))
        for row in rows:
            key = row["case"], row["revision"], row["method"]
            metric = row["metric"]
            expected.remove((key, metric))
            item = records[key]
            self.assertEqual(row["unit"], data["fields"][metric][0])
            self.assertEqual(row["decision"], item["status"])
            self.assertEqual(row["reason"], " | ".join(item["reasons"]))
            self.assertEqual(row["record"], item["record"])
            self.assertEqual(row["other"], item.get("other") or item.get("second") or "")
            for label, side in [("left", "A"), ("right", "B")]:
                values = item[side].get(metric, [])
                self.assertEqual(row[label], item[label])
                self.assertEqual(int(row[label + "_n"]), len(values))
                for field, statistic in [("min", min), ("median", median), ("max", max)]:
                    value = row[label + "_" + field]
                    if values:
                        self.assertEqual(float(value), statistic(values), (key, metric, side, field))
                    else:
                        self.assertEqual(value, "", (key, metric, side, field))
        self.assertFalse(expected)
