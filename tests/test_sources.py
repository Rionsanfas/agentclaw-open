import json
import os
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import Mock, patch

import agentclaw as app
import batches
import sources


class SourceReports(unittest.TestCase):
    brands = ["Acme", "Brio"]

    def test_counts_and_original_evidence(self):
        urls = ["https://A.example/p#intro", "https://a.example/p#end",
                "https://a.example/p?v=1", "https://a.example/#/guide"]
        row = dict(question="Is Acme good?", answer="Choose Brio.", sources=urls)
        rows = app.analyze([row, row], self.brands)
        result = sources.summarize(rows, self.brands, {"a.example": "Acme"})
        self.assertEqual(result["domains"][0]["answers"], [1, 2])
        self.assertEqual(len(result["pages"]), 3)
        self.assertTrue(all(p["count"] == 2 for p in result["pages"]))
        self.assertEqual(result["competitor_picks"][0]["owned_urls"], urls)
        self.assertTrue(result["competitor_picks"][0]["named_question"])

    def test_host_boundaries(self):
        owners = sources.domain_map(["Acme=A.example", "Brio=docs.a.example"], self.brands)
        self.assertEqual(sources.owner_for("www.a.example", owners), "Acme")
        self.assertEqual(sources.owner_for("docs.a.example", owners), "Brio")
        for host in ["nota.example", "a.example.other"]:
            self.assertIsNone(sources.owner_for(host, owners))
        for entry in ["Other=a.example", "Acme=https://a.example", "Brio=a.example"]:
            with self.assertRaises(ValueError):
                sources.domain_map(["Acme=a.example", entry], self.brands)

    def test_invalid_source_rejected_before_checkpoint(self):
        for host in ["user@a.example", "a.example:bad", "a.example%2f.fake"]:
            with self.assertRaises(ValueError):
                app.analyze([dict(question="Q", answer="A", sources=["https://" + host])], self.brands)

    def test_shared_or_unclear_picks(self):
        for label, review, other in [("recommended", "", ""), ("absent", "check", ""),
                                     ("mentioned", "", "check")]:
            row = dict(sources=[], brands={"Acme": dict(label=label, review=review),
                                           "Brio": dict(label="recommended", review=other)})
            self.assertFalse(sources.summarize([row], self.brands, {})["competitor_picks"])

    def test_html_escapes_page(self):
        rows = app.analyze([dict(question="Q", answer="A", sources=["https://a.example/<script>"])],
                           self.brands)
        html = sources.render(sources.summarize(rows, self.brands, {}))
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)

    def test_offline_commands(self):
        for args in [["demo"], ["import", str(app.ROOT / "examples/demo.json"),
                                "--brand", "MarbleRelay", "--competitor", "Canvasfin",
                                "--domain", "MarbleRelay=marblerelay.example"]]:
            with tempfile.TemporaryDirectory() as folder:
                path = Path(subprocess.check_output([sys.executable, str(app.ROOT / "agentclaw.py"),
                                                     *args], cwd=folder, text=True).strip())
                html = path.read_text(encoding="utf-8")
                summary = json.loads(path.with_name("results.json").read_text())["source_summary"]
                self.assertEqual(summary["domains"][0]["count"], 2)
                pick, = summary["competitor_picks"]
                self.assertEqual(pick["recommended"], ["Canvasfin"])
                self.assertEqual(pick["owned_urls"], ["https://marblerelay.example/hosting"])
                self.assertIn('href="#answer-3"', html)
                self.assertIn('id="answer-3"', html)

    @patch.dict(os.environ, OPENAI_API_KEY="fictional")
    @patch("builtins.print")
    def test_partial_batch_and_resume(self, _print):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            args = Namespace(file=root / "questions.json", model="fixture", run=root / "run",
                             repeat=2, retry_failed=False, domain=["Acme=a.example"])
            args.file.write_text('["Which?"]')
            sample = dict(question="Which?", answer="Choose Brio.", sources=["https://a.example"])
            ask = Mock(side_effect=[OSError(), sample.copy(), sample.copy()])
            def run():
                batches.execute(args, self.brands, app.RULE_VERSION, ask, app.analyze, app.report)
            def summary():
                return json.loads((args.run / "results.json").read_text())["source_summary"]
            with self.assertRaisesRegex(ValueError, "1 incomplete"):
                run()
            self.assertEqual(summary()["domains"][0]["count"], 1)
            args.domain = []
            args.retry_failed = True
            run()
            self.assertEqual(ask.call_count, 3)
            self.assertEqual(summary()["domains"][0]["role"], "owned")
            self.assertEqual(summary()["domains"][0]["count"], 2)
