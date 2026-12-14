import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import agentclaw as app
from comparison import compare_runs


def run(answer, **metadata):
    rows = [{"question": "Which CRM?", "answer": answer}]
    return {"origin": "Imported answers", "provider": "Example", "model": "one",
            "rules": app.RULE_VERSION, "results": app.analyze(rows, ["Acme"]), **metadata}


class DecisionTests(unittest.TestCase):
    def test_false_endorsements(self):
        cases = [
            ("I can’t recommend Acme.", "discouraged"),
            ("I cannot recommend Acme.", "discouraged"),
            ("You should not use Acme.", "discouraged"),
            ("I use Acme.", "mentioned"),
            ("We don't use Acme.", "mentioned"),
            ("I refuse Acme.", "mentioned"),
            ("You should use Acme.", "recommended"),
            ("Don't avoid Acme.", "mentioned"),
        ]
        for answer, expected in cases:
            with self.subTest(answer=answer):
                self.assertEqual(app.classify(answer, "Acme")["label"], expected)

    def test_condition_after_choice(self):
        finding = app.classify("Choose Acme if you can self-host.", "Acme")
        self.assertEqual(finding["review"], "conditional")
        self.assertEqual(finding["label"], "mentioned")

    def test_contradiction(self):
        rows = run("Choose Acme. Avoid Acme.")["results"]
        finding = rows[0]["brands"]["Acme"]
        self.assertEqual(finding["review"], "conflicting advice")
        self.assertEqual(finding["conflicting_quotes"], ["Choose Acme.", "Avoid Acme."])
        self.assertIn("Review required", app.report(rows, "test"))


class ComparisonTests(unittest.TestCase):
    def test_change_with_evidence(self):
        pair = compare_runs(run("Compare Acme."), run("Choose Acme."))["pairs"][0]
        self.assertEqual(pair["status"], "changed")
        self.assertEqual(pair["before"]["evidence"], "Compare Acme.")
        self.assertEqual(pair["after"]["label"], "recommended")

    def test_review(self):
        for other in [run("Choose Acme.", model="two"), run("Choose Acme.", provider="Other"),
                      run("Choose Acme.", rules="1"), run("Choose Acme if eligible.")]:
            self.assertEqual(compare_runs(run("Avoid Acme."), other)["pairs"][0]["status"], "review")

    def test_missing_is_distinct_from_absent(self):
        after = run("Choose Other.")
        self.assertEqual(compare_runs(after, after)["pairs"][0]["status"], "unchanged")
        before = run("Choose Acme.")
        after["results"][0]["question"] = "Which inbox?"
        statuses = {p["status"] for p in compare_runs(before, after)["pairs"]}
        self.assertEqual(statuses, {"missing_after", "missing_before"})

    def test_duplicate(self):
        duplicate = run("Choose Acme.")
        duplicate["results"] *= 2
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            compare_runs(duplicate, duplicate)

    def test_legacy_import(self):
        old = {"origin": "Imported answers", "results": run("Choose Acme.")["results"]}
        result = compare_runs(old, old)
        self.assertIn("provider unverified", result["warnings"])
        self.assertEqual(result["pairs"][0]["status"], "review")

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            cli = [sys.executable, str(app.ROOT / "agentclaw.py")]
            path = subprocess.check_output(cli + [
                "import", str(app.ROOT / "examples/demo.json"), "--brand", "MarbleRelay",
                "--provider", "Example", "--model", "one"
            ], cwd=folder, text=True).strip()
            saved = Path(path).with_name("results.json")
            data = json.loads(subprocess.check_output(cli + ["compare", saved, saved], cwd=folder))
            self.assertEqual([p["status"] for p in data["pairs"]], ["unchanged"] * 3)
