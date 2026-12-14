"""AgentClaw Open • scan and review buyer answers locally."""
import argparse
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

import benchmark

ROOT = Path(__file__).resolve().parent
RULES = [
    ("discouraged", r"(?:avoid|skip|rule out|don't choose|do not recommend|wouldn't recommend)\s+$"),
    ("recommended", r"(?:recommend|my first choice is|best pick[^:]*:|go with|choose|use|pick|start with)\s+$"),
    ("shortlisted", r"(?:compare|comparison with|evaluate|shortlist(?: would be| is)?|trial|consider)\s+(?:[^.!?]{1,60}\s+(?:and|or|with)\s+)?$"),
]


def classify(answer, brand, aliases=()):
    names = "|".join(re.escape(n) for n in [brand, *aliases])
    target = re.compile(rf"(?<!\w)(?:{names})(?!\w)", re.I)
    result = {"label": "absent", "evidence": None}
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", answer):
        visible = re.sub(r"https?://\S+", "", sentence, flags=re.I)
        visible = visible.replace("*", "").replace("’", "'")
        for match in target.finditer(visible):
            prefix = visible[:match.start()].lower()
            suffix = visible[match.end():].lower()
            if result["label"] == "absent":
                result = {"label": "mentioned", "evidence": sentence}
            if re.search(r"\b(?:if|unless)\b", prefix):
                continue
            for label, pattern in RULES:
                if re.search(pattern, prefix):
                    if label == "recommended" and re.search(r"\b(?:not|never|don't|wouldn't)\s+\w+\s+$", prefix):
                        break
                    if label != "shortlisted":
                        return {"label": label, "evidence": sentence}
                    result = {"label": label, "evidence": sentence}
            if re.match(r"\s+(?:is worth (?:a look|evaluating)|(?:is a candidate|are candidates) to (?:evaluate|consider))", suffix):
                result = {"label": "shortlisted", "evidence": sentence}
    return result


def parse_response(payload):
    if payload.get("status") != "completed":
        raise ValueError("OpenAI did not complete the answer")
    parts, sources = [], []
    for item in payload.get("output", []):
        if item.get("type") != "message":
            continue
        for part in item["content"]:
            if part["type"] == "output_text":
                parts.append(part["text"])
                for note in part.get("annotations", []):
                    if note["type"] == "url_citation" and note["url"] not in sources:
                        sources.append(note["url"])
    answer = "\n".join(parts).strip()
    if not answer:
        raise ValueError("No usable answer returned")
    return answer, sources


def ask(question, model):
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise ValueError("Set OPENAI_API_KEY to run a live scan")
    body = {"model": model, "input": question, "store": False,
            "tools": [{"type": "web_search"}], "tool_choice": "required"}
    request = urllib.request.Request(
        "https://api.openai.com/v1/responses", json.dumps(body).encode(),
        {"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(request, timeout=120) as response:
        answer, sources = parse_response(json.load(response))
    return {"question": question, "answer": answer, "sources": sources}


def analyze(rows, brands):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a nonempty JSON array of answers")
    validate_brands(brands)
    results = []
    for row in rows:
        if not isinstance(row, dict) or any(
            not isinstance(row.get(k), str) or not row[k].strip() for k in ("question", "answer")
        ):
            raise ValueError("Every row needs a question and an answer")
        sources = row.get("sources", [])
        if not isinstance(sources, list) or any(
            not isinstance(url, str) or urlsplit(url).scheme not in ("https", "http")
            or not urlsplit(url).hostname for url in sources
        ):
            raise ValueError("Expected a list of HTTP(S) source URLs")
        results.append({"question": row["question"], "answer": row["answer"], "sources": sources,
                        "brands": {name: classify(row["answer"], name) for name in brands}})
    return results


def validate_brands(brands):
    if not brands or any(not name.strip() for name in brands) or len(set(b.casefold() for b in brands)) != len(brands):
        raise ValueError("Supply distinct, nonempty brand names")


def report(results, origin):
    page = ['''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AgentClaw Open | Answer review</title>
<style>
body{background:#f5f6f1;color:#152f2d;font:16px/1.55 system-ui;margin:5% auto;padding:0 5%;max-width:940px}
h1{font-size:clamp(32px,6vw,54px);letter-spacing:-.05em;margin:.2em 0}
h2{font-size:20px}section,article{background:white;border:1px solid #d7e1d9;border-radius:14px;padding:20px;margin:20px 0;overflow:auto}
table{width:100%;text-align:right;border-collapse:collapse}th,td{padding:10px;border-bottom:1px solid #eee}th:first-child{text-align:left}
a,strong{color:#006951}p{white-space:pre-wrap;overflow-wrap:anywhere}summary{cursor:pointer}
</style><strong>AGENTCLAW OPEN</strong><h1>Answer review</h1>''',
            f'{escape(origin)} · {len(results)} answers · Rule-based estimates',
            '<section><table><tr><th>Brand</th>']
    page.extend(f"<th>{label.title()}</th>" for label in benchmark.LABELS)
    page.append("</tr>")
    for name in results[0]["brands"]:
        labels = [row["brands"][name]["label"] for row in results]
        page.append(f"<tr><th>{escape(name)}</th>")
        page.extend(f"<td>{labels.count(label)}</td>" for label in benchmark.LABELS)
        page.append("</tr>")
    page.append("</table></section>")
    for row in results:
        page.append(f'<article><h2>{escape(row["question"])}</h2>')
        for name, finding in row["brands"].items():
            page.append(f'<p><strong>{escape(name)}</strong> · {finding["label"]}')
            if finding["evidence"]:
                page.append("<br>" + escape(finding["evidence"]))
            page.append("</p>")
        page.append(f'<details><summary>Full answer</summary><p>{escape(row["answer"])}</p></details>')
        for url in row["sources"]:
            page.append(f'<a href="{escape(url)}">{escape(urlsplit(url).hostname)}</a> ')
        page.append("</article>")
    return "".join(page) + "</html>"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo")
    commands.add_parser("evaluate")
    for name in ("import", "scan"):
        command = commands.add_parser(name)
        command.add_argument("--brand", required=True)
        command.add_argument("--competitor", action="append", default=[])
        if name == "import":
            command.add_argument("file", type=Path)
        else:
            command.add_argument("--question", required=True)
            command.add_argument("--model", required=True)
    args = parser.parse_args()
    if args.command == "evaluate":
        gold = benchmark.load_dataset(benchmark.DATASET)
        predictions = {key: classify(row["answer"], row["brand"], row["aliases"])
                       for key, row in gold.items()}
        print(json.dumps(benchmark.score(gold, predictions), indent=2, ensure_ascii=False))
        return
    if args.command == "demo":
        brands = ["MarbleRelay", "Torren Desk", "Canvasfin"]
        origin = "Fictional demo"
        rows = json.loads((ROOT / "examples/demo.json").read_text(encoding="utf-8"))
    else:
        brands = [b.strip() for b in [args.brand, *args.competitor]]
        if args.command == "import":
            origin = "Imported answers"
            rows = json.loads(args.file.read_text(encoding="utf-8"))
        else:
            validate_brands(brands)
            if not args.question.strip():
                raise ValueError("The question is empty")
            origin = "OpenAI API · " + args.model
            rows = [ask(args.question, args.model)]
    results = analyze(rows, brands)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder = Path("runs") / stamp
    folder.mkdir(parents=True)
    data = {"origin": origin, "timestamp": stamp, "results": results}
    (folder / "results.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    path = folder / "report.html"
    path.write_text(report(results, origin), encoding="utf-8")
    print(path.resolve())


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"Scan failed: {error}")
