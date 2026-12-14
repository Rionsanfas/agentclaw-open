import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import agentclaw as app


class ScannerTests(unittest.TestCase):
    def test_signals(self):
        cases = [
            ("https://acme.example", "absent"),
            ("AcmePlus is great.", "absent"),
            ("Acme has an API.", "mentioned"),
            ("Compare X and Acme.", "shortlisted"),
            ("I recommend **Acme**.", "recommended"),
            ("I wouldn't recommend Acme.", "discouraged"),
            ("If you need SSO, choose Acme.", "mentioned"),
        ]
        for answer, label in cases:
            with self.subTest(answer=answer):
                self.assertEqual(app.classify(answer, "Acme")["label"], label)

    def test_same_answer_different_targets(self):
        answer = "Avoid Acme. Choose Brio."
        self.assertEqual(app.classify(answer, "Acme")["label"], "discouraged")
        self.assertEqual(app.classify(answer, "Brio")["evidence"], "Choose Brio.")

    def test_bad_data(self):
        for rows, brands in [([], ["A"]), ([{}], ["A"]), ([{}], ["A", "a"]),
                             ([dict(answer="A", question="?", sources=["javascript:x"])], ["A"])]:
            with self.assertRaises(ValueError):
                app.analyze(rows, brands)

    def test_html_escapes_input(self):
        rows = app.analyze([dict(answer="<script>alert(1)</script>", question="?")], ["A"])
        self.assertNotIn("<script>", app.report(rows, "test"))

    def test_incomplete_answer(self):
        with self.assertRaises(ValueError):
            app.parse_response({"status": "incomplete"})

    @patch.dict("os.environ", {"OPENAI_API_KEY": "test-placeholder"})
    @patch("agentclaw.urllib.request.urlopen")
    def test_openai_request(self, send):
        citation = {"type": "url_citation", "url": "https://example.org"}
        part = {"type": "output_text", "text": "Choose A.", "annotations": [citation, citation]}
        payload = {"status": "completed", "output": [{"type": "message", "content": [part]}]}
        send.return_value.__enter__.return_value.read.return_value = json.dumps(payload).encode()
        row = app.ask("Best CRM?", "example")
        self.assertEqual(row["sources"], ["https://example.org"])
        self.assertEqual(json.loads(send.call_args.args[0].data)["input"], "Best CRM?")

    def test_import(self):
        with tempfile.TemporaryDirectory() as folder:
            path = subprocess.check_output([
                sys.executable, str(app.ROOT / "agentclaw.py"), "import",
                str(app.ROOT / "examples/demo.json"), "--brand", "MarbleRelay"
            ], cwd=folder, text=True).strip()
            self.assertTrue(Path(path).exists())
            data = json.loads(Path(path).with_name("results.json").read_text())
            self.assertEqual(len(data["results"]), 3)
