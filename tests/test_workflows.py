import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import Mock, patch

import agentclaw as app
import benchmark
from batches import execute
from comparison import compare_runs, render_comparison
from pages import compare_pages


class Decisions(unittest.TestCase):
    def test_benchmark_markup(self):
        import re
        for row in benchmark.load_dataset(benchmark.DATASET).values():
            if row["label"] == "absent" or "](http" in row["answer"]:
                continue
            names = "|".join(map(re.escape, [row["brand"], *row["aliases"]]))
            pattern = re.compile(r"(?<!\w)(?:" + names + r")(?!\w)", re.I)
            expected = app.classify(row["answer"], row["brand"], row["aliases"])
            for fmt in ["**{}**", "_{}_", "[{}](https://example.org/p)", "**[{}](https://example.org/p)**"]:
                answer = pattern.sub(lambda m: fmt.format(m[0]), row["answer"])
                actual = app.classify(answer, row["brand"], row["aliases"])
                self.assertEqual(actual["label"], expected["label"], row["id"])
                self.assertIn(actual["evidence"], answer)

    def test_decisions(self):
        for text, label in [
            ("Can you recommend Acme?", "mentioned"),
            ("I cannot in good faith recommend Acme.", "discouraged"),
            ("Acme is my top pick.", "recommended"),
            ("I recommend against using Acme.", "discouraged"),
            ("I recommend Acme or Brio.", "shortlisted"),
            ("I recommend Brio or Acme.", "shortlisted"),
            ("The vendor says “I recommend Acme.”", "mentioned"),
            ("I recommend Acme only for enterprise teams.", "mentioned"),
            ("I recommend Acme. Actually, choose Brio instead.", "mentioned"),
        ]:
            self.assertEqual(app.classify(text, "Acme")["label"], label, text)
        self.assertEqual(app.classify("A linear workflow.", "Linear")["review"], "check brand identity")

    def test_overlapping_names(self):
        row = app.analyze([dict(question="Is Acme Pro good?", answer="Choose Acme Pro.")],
                          ["Acme", "Acme Pro"])[0]
        self.assertEqual(row["brands"]["Acme"]["label"], "absent")
        self.assertEqual(row["brands"]["Acme Pro"]["label"], "recommended")

    def test_citation_spans(self):
        notes = [dict(type="url_citation", url="https://example.org", start_index=i, end_index=i+1)
                 for i in (0, 2)]
        parts = [dict(type="output_text", text="Intro"), dict(type="output_text", text="A B", annotations=notes)]
        spans = []
        text, urls = app.parse_response(dict(status="completed", output=[dict(type="message", content=parts)]), spans)
        self.assertEqual(len(urls), 1)
        self.assertEqual([text[c["start"]:c["end"]] for c in spans], ["A", "B"])

    def test_source_and_evidence_drift(self):
        def saved(reason, url):
            row = dict(question="<script>?", answer=f"Choose Acme because {reason}.", sources=[url])
            return dict(origin="Fictional demo", results=app.analyze([row], ["Acme"]))
        diff = compare_runs(saved("cheap", "https://a.example"), saved("fast", "https://b.example"))
        pair = diff["pairs"][0]
        self.assertEqual(pair["status"], "changed")
        self.assertFalse(pair["changes"]["label_changed"])
        self.assertTrue(pair["changes"]["evidence_changed"])
        self.assertEqual(pair["changes"]["added_sources"], ["https://b.example"])
        self.assertNotIn("<script>", render_comparison(diff))


class Workflows(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        questions = self.root / "questions.json"
        questions.write_text('["Which CRM?"]')
        self.args = Namespace(file=questions, run=self.root / "run", model="test",
                              repeat=3, retry_failed=False)

    def batch(self, ask):
        with patch.dict("os.environ", OPENAI_API_KEY="fake"), patch("builtins.print"):
            execute(self.args, ["Acme"], app.RULE_VERSION, ask, app.analyze, app.report)

    def test_retry_only_failures(self):
        answer = dict(question="Which CRM?", answer="Use Acme.")
        ask = Mock(side_effect=[answer.copy(), TimeoutError(), answer.copy(), answer.copy()])
        with self.assertRaises(ValueError):
            self.batch(ask)
        path = self.args.run / "results.json"
        partial = json.loads(path.read_text())
        self.assertEqual(len(partial["results"]), 2)
        self.assertEqual(partial["incomplete"][0]["sample"], 2)
        self.args.retry_failed = True
        self.batch(ask)
        self.batch(ask)
        self.assertEqual(ask.call_count, 4)
        complete = json.loads(path.read_text())
        self.assertEqual(complete["incomplete"], [])
        self.assertEqual([p["status"] for p in compare_runs(partial, complete)["pairs"]],
                         ["unchanged", "missing_before", "unchanged"])
        self.args.model = "different"
        with self.assertRaises(ValueError):
            self.batch(ask)

    def test_interrupt(self):
        ask = Mock(side_effect=KeyboardInterrupt)
        with self.assertRaises(KeyboardInterrupt):
            self.batch(ask)
        later = Mock(side_effect=lambda q, m: dict(question=q, answer="Choose Acme."))
        with self.assertRaises(ValueError):
            self.batch(later)
        self.assertEqual(later.call_count, 2)

    def test_preview_and_cap(self):
        self.args.run = None
        ask = Mock()
        self.batch(ask)
        self.args.repeat = 101
        with self.assertRaises(ValueError):
            self.batch(ask)
        ask.assert_not_called()

    def test_search_console(self):
        a, b = self.root / "a.csv", self.root / "b.csv"
        header = "Top pages,Clicks,Impressions\n"
        a.write_text(header + "https://a.example,2,20\nhttps://b.example,0,0\n")
        b.write_text(header + "https://a.example,6,30\n")
        run = self.root / "results.json"
        run.write_text(json.dumps({"results": [{"sources": ["https://a.example"] * 2}]}))
        args = Namespace(before=a, after=b, run=run, scope="search",
                         before_dates="2026-01-01:2026-01-07", after_dates="2026-01-08:2026-01-14")
        first, second = compare_pages(args)["pages"]
        self.assertAlmostEqual(first["delta"]["ctr"], 0.1)
        self.assertEqual(first["answers_listing_url"], 1)
        self.assertIsNone(second["delta"])
        args.after_dates = args.before_dates
        with self.assertRaises(ValueError):
            compare_pages(args)
