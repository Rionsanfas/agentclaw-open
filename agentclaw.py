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
RULE_VERSION = "2"
NEGATION = r"\b(?:do not|would not|cannot|can't|don't|wouldn't|shouldn't|should not|never|not)"
DIRECTIVE = r"(?:recommend|choose|use|pick|go with|start with)"
SHORTLIST = re.compile(
    r"\b(?:compare|comparison with|evaluate|shortlist(?: would be| is)?|trial|consider)"
    r"\s+(?:[^.!?]{1,60}\s+(?:and|or|with)\s+)?$"
)


def signal(prefix, suffix):
    """Return a local decision cue, or a reason to defer to a reader."""
    if re.match(r"\s+is worth (?:a look|evaluating)", suffix):
        return "shortlisted"
    if re.search(r"\b(?:if|unless)\b", prefix + " " + suffix):
        return "conditional"
    if re.search(NEGATION + r"\s+(?:avoid|skip|rule out)\s+$", prefix):
        return "negated rejection"
    if re.search(r"\b(?:i|we|they) (?:don't|do not|never) use\s+$", prefix):
        return "mentioned"
    if re.search(NEGATION + r"\s+(?:\w+ly\s+)?" + DIRECTIVE + r"\s+$", prefix):
        return "discouraged"
    if re.search(r"\b(?:avoid|skip|rule out)\s+$", prefix):
        return "discouraged"
    if re.search(r"\b(?:i|we|they|you|customers|users)\s+(?:use|choose|pick)\s+$", prefix):
        return "mentioned"
    if re.search(r"\b(?:my first choice is|best pick[^:]*:|" + DIRECTIVE + r")\s+$", prefix):
        return "recommended"
    if SHORTLIST.search(prefix) or re.match(
        r"\s+(?:is a candidate|are candidates) to (?:evaluate|consider)",
        suffix,
    ):
        return "shortlisted"
    return "mentioned"


def classify(answer, brand, aliases=()):
    names = "|".join(re.escape(n) for n in [brand, *aliases])
    target = re.compile(rf"(?<!\w)(?:{names})(?!\w)", re.I)
    evidence = {}
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", answer):
        visible = re.sub(r"https?://\S+", "", sentence, flags=re.I)
        visible = visible.replace("*", "").replace("’", "'")
        for match in target.finditer(visible):
            cue = signal(visible[:match.start()].lower(), visible[match.end():].lower())
            evidence.setdefault(cue, sentence)
    if not evidence:
        return {"label": "absent", "evidence": None}
    if "recommended" in evidence and "discouraged" in evidence:
        return {"label": "mentioned", "review": "conflicting advice",
                "evidence": next(iter(evidence.values())),
                "conflicting_quotes": [evidence["recommended"], evidence["discouraged"]]}
    for label in ("discouraged", "recommended", "shortlisted"):
        if label in evidence:
            return {"label": label, "evidence": evidence[label]}
    for reason in ("conditional", "negated rejection"):
        if reason in evidence:
            return {"label": "mentioned", "evidence": evidence[reason], "review": reason}
    return {"label": "mentioned", "evidence": evidence["mentioned"]}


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
            if finding.get("review"):
                page.append(" · Review required (" + escape(finding["review"]) + ")")
            if finding.get("conflicting_quotes"):
                for quote in dict.fromkeys(finding["conflicting_quotes"]):
                    page.append("<br>" + escape(quote))
            elif finding["evidence"]:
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
    compare = commands.add_parser("compare", help="Compare saved results locally as JSON")
    compare.add_argument("before", type=Path)
    compare.add_argument("after", type=Path)
    for name in ("import", "scan"):
        command = commands.add_parser(name)
        command.add_argument("--brand", required=True)
        command.add_argument("--competitor", action="append", default=[])
        if name == "import":
            command.add_argument("file", type=Path)
            command.add_argument("--provider")
            command.add_argument("--model")
        else:
            command.add_argument("--question", required=True)
            command.add_argument("--model", required=True)
    args = parser.parse_args()
    if args.command == "compare":
        from comparison import compare_runs
        runs = [json.loads(path.read_text(encoding="utf-8")) for path in (args.before, args.after)]
        print(json.dumps(compare_runs(*runs), indent=2, ensure_ascii=False))
        return
    if args.command == "evaluate":
        gold = benchmark.load_dataset(benchmark.DATASET)
        predictions = {key: classify(row["answer"], row["brand"], row["aliases"])
                       for key, row in gold.items()}
        print(json.dumps(benchmark.score(gold, predictions), indent=2, ensure_ascii=False))
        return
    provider = model = None
    if args.command == "demo":
        brands = ["MarbleRelay", "Torren Desk", "Canvasfin"]
        origin = "Fictional demo"
        rows = json.loads((ROOT / "examples/demo.json").read_text(encoding="utf-8"))
    else:
        brands = [b.strip() for b in [args.brand, *args.competitor]]
        if args.command == "import":
            provider = (args.provider or "").strip() or None
            model = (args.model or "").strip() or None
            origin = "Imported answers"
            rows = json.loads(args.file.read_text(encoding="utf-8"))
        else:
            validate_brands(brands)
            if not args.model.strip():
                raise ValueError("The model is empty")
            if not args.question.strip():
                raise ValueError("The question is empty")
            provider, model = "OpenAI", args.model
            origin = "OpenAI API · " + args.model
            rows = [ask(args.question, args.model)]
    results = analyze(rows, brands)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder = Path("runs") / stamp
    folder.mkdir(parents=True)
    data = {"origin": origin, "timestamp": stamp, "results": results,
            "provider": provider, "model": model, "rules": RULE_VERSION}
    (folder / "results.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    path = folder / "report.html"
    path.write_text(report(results, origin), encoding="utf-8")
    print(path.resolve())


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"Scan failed: {error}")
