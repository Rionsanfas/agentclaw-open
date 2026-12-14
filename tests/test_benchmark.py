import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from benchmark import DATASET, LABELS, load_dataset, read_records, score

ROOT = Path(__file__).resolve().parent.parent


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.gold = load_dataset(DATASET)
        self.predictions = {
            case_id: {"id": case_id, "label": row["label"]}
            for case_id, row in self.gold.items()
        }

    def temporary_file(self, content):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "records.jsonl"
        path.write_text(content, encoding="utf-8")
        return path

    def run_cli(self, *args, input_text=None):
        return subprocess.run(
            [sys.executable, *args],
            cwd=ROOT,
            input=input_text,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_dataset_coverage(self):
        counts = {label: 0 for label in LABELS}
        for row in self.gold.values():
            counts[row["label"]] += 1
        self.assertEqual(counts, dict.fromkeys(LABELS, 6))

    def test_perfect_score(self):
        report = score(self.gold, self.predictions)
        self.assertEqual(report["accuracy"], 1.0)
        self.assertEqual(report["macro_f1"], 1.0)
        self.assertEqual(report["errors"], [])

    def test_error_metrics(self):
        self.predictions["0d01c27c3006"]["label"] = "mentioned"
        report = score(self.gold, self.predictions)
        self.assertEqual(report["correct"], 29)
        self.assertEqual(report["confusion"]["absent"]["mentioned"], 1)
        self.assertAlmostEqual(report["per_label"]["absent"]["recall"], 5 / 6)
        self.assertAlmostEqual(report["per_label"]["mentioned"]["precision"], 6 / 7)
        self.assertEqual(report["errors"][0]["id"], "0d01c27c3006")

    def test_missing_and_unknown_ids(self):
        self.predictions.pop("0d01c27c3006")
        self.predictions["wrong"] = {"id": "wrong", "label": "absent"}
        with self.assertRaisesRegex(ValueError, "missing IDs: 0d01c27c3006.*unknown IDs: wrong"):
            score(self.gold, self.predictions)

    def test_duplicate_id(self):
        row = json.dumps(self.predictions["0d01c27c3006"])
        path = self.temporary_file(f"{row}\n{row}\n")
        with self.assertRaisesRegex(ValueError, "duplicate ID"):
            read_records(path)

    def test_invalid_label(self):
        path = self.temporary_file('{"id":"0d01c27c3006","label":"unknown"}\n')
        with self.assertRaisesRegex(ValueError, "expected one of"):
            read_records(path)

    def test_invalid_json(self):
        path = self.temporary_file('{"broken"\n')
        with self.assertRaisesRegex(ValueError, ":1:"):
            read_records(path)

    def test_evidence_must_quote_answer(self):
        row = {**self.gold["73419819dae7"], "evidence": "Text absent from the answer"}
        path = self.temporary_file(json.dumps(row))
        with self.assertRaisesRegex(ValueError, "quote an exact passage"):
            load_dataset(path)

    def test_absent_case_requires_explicit_null(self):
        row = dict(self.gold["0d01c27c3006"])
        row.pop("evidence")
        path = self.temporary_file(json.dumps(row))
        with self.assertRaisesRegex(ValueError, "evidence is required"):
            load_dataset(path)

    def test_cli_rejects_incomplete_predictions(self):
        path = self.temporary_file(json.dumps(self.predictions["0d01c27c3006"]))
        result = self.run_cli("benchmark.py", "score", str(path))
        self.assertEqual(result.returncode, 2)
        self.assertIn("missing IDs", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_cli_export_baseline_and_score(self):
        exported = self.run_cli("benchmark.py", "export")
        self.assertEqual(exported.returncode, 0, exported.stderr)
        cases = [json.loads(line) for line in exported.stdout.splitlines()]
        self.assertEqual(len(cases), len(self.gold))
        for row in cases:
            self.assertEqual(set(row), {"id", "question", "answer", "brand", "aliases"})

        baseline = self.run_cli("examples/name_match.py", input_text=exported.stdout)
        self.assertEqual(baseline.returncode, 0, baseline.stderr)
        predictions = self.temporary_file(baseline.stdout)
        result = self.run_cli("benchmark.py", "score", str(predictions), "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["cases"], len(self.gold))
        self.assertEqual(report["correct"], 11)
        self.assertAlmostEqual(report["macro_f1"], (10 / 11 + 12 / 31) / 5)
        self.assertIn("6ea98db47da6", {error["id"] for error in report["errors"]})


if __name__ == "__main__":
    unittest.main()
