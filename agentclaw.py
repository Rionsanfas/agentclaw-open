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
import sources as source_report

ROOT = Path(__file__).resolve().parent
RULE_VERSION = "3"
NEGATION = r"\b(?:do not|would not|cannot|can't|don't|wouldn't|shouldn't|should not|never|not)"
DIRECTIVE = r"(?:recommend|choose|use|pick|go with|start with)"
SHORTLIST = re.compile(
    r"\b(?:compare|comparison with|evaluate|shortlist(?: would be| is)?|trial|consider)"
    r"\s+(?:[^.!?]{1,60}\s+(?:and|or|with)\s+)?$"
)


def signal(prefix, suffix):
    """Return a local decision cue, or a reason to defer to a reader."""
    if suffix.rstrip().endswith("?"):
        return "question"
    if re.search(r"""(?:says?|said|claims?|writes?|wrote|according to)\b.*["“‘]""", prefix):
        return "attributed quote"
    if re.search(r"\bonly (?:for|when|if)\b", prefix + " " + suffix):
        return "conditional"
    if re.search(r"\brecommend against (?:using |choosing )?$", prefix):
        return "discouraged"
    if re.search(NEGATION + r"\s+(?:in good faith|in good conscience|really|personally)\s+" + DIRECTIVE + r"\s+$", prefix):
        return "discouraged"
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
    if re.search(r"\brecommend\s+$", prefix) and re.match(r"\s+or\s+\w", suffix):
        return "shortlisted"
    if re.search(r"\brecommend\s+[^,.!?]{1,60}\s+or\s+$", prefix):
        return "shortlisted"
    if re.match(r"\s+is (?:my|our) (?:top pick|first choice)\b", suffix):
        return "recommended"
    if re.search(r"\b(?:my first choice is|best pick[^:]*:|" + DIRECTIVE + r")\s+$", prefix):
        return "recommended"
    if SHORTLIST.search(prefix) or re.match(
        r"\s+(?:is a candidate|are candidates) to (?:evaluate|consider)",
        suffix,
    ):
        return "shortlisted"
    return "mentioned"


def visible_text(text):
    text = re.sub(r"\[([^\]\n]+)\]\((?:[^()\n]|\([^()\n]*\))*\)", r"\1", text)
    text = re.sub(r"https?://\S+", "", text, flags=re.I)
    text = re.sub(r"(?<!\w)_{1,2}([^_\n]+)_{1,2}(?!\w)", r"\1", text)
    return text.replace("*", "").replace("’", "'").replace("\x60", "")


def classify(answer, brand, aliases=(), *, brands=()):
    names = "|".join(re.escape(n) for n in [brand, *aliases])
    target = re.compile(rf"(?<!\w)(?:{names})(?!\w)", re.I)
    longer = [other for other in brands if len(other) > len(brand) and target.search(other)]
    evidence = {}
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", answer):
        visible = visible_text(sentence)
        blocked = [span.span() for other in longer
                   for span in re.finditer(r"(?<!\w)" + re.escape(other) + r"(?!\w)", visible, re.I)]
        for match in target.finditer(visible):
            if any(start <= match.start() and match.end() <= end for start, end in blocked):
                continue
            cue = signal(visible[:match.start()].lower(), visible[match.end():].lower())
            if cue == "mentioned" and brand.istitle() and match.group().islower():
                cue = "check brand identity"
            evidence.setdefault(cue, sentence)
    if not evidence:
        return {"label": "absent", "evidence": None}
    if "recommended" in evidence and "discouraged" in evidence:
        return {"label": "mentioned", "review": "conflicting advice",
                "evidence": next(iter(evidence.values())),
                "conflicting_quotes": [evidence["recommended"], evidence["discouraged"]]}
    if "recommended" in evidence:
        tail = answer.split(evidence["recommended"], 1)[-1]
        if re.search(r"\b(?:actually|instead)\b", tail, re.I):
            return {"label": "mentioned", "review": "possible reversal",
                    "evidence": evidence["recommended"]}
    for label in ("discouraged", "recommended", "shortlisted"):
        if label in evidence:
            return {"label": label, "evidence": evidence[label]}
    for reason in ("conditional", "negated rejection", "question", "attributed quote", "check brand identity"):
        if reason in evidence:
            return {"label": "mentioned", "evidence": evidence[reason], "review": reason}
    return {"label": "mentioned", "evidence": evidence["mentioned"]}


def parse_response(payload, citations=None):
    if payload.get("status") != "completed":
        raise ValueError("OpenAI did not complete the answer")
    parts, sources = [], []
    for item in payload.get("output", []):
        if item.get("type") != "message":
            continue
        for part in item["content"]:
            if part["type"] == "output_text":
                offset = sum(len(text) + 1 for text in parts)
                parts.append(part["text"])
                for note in part.get("annotations", []):
                    if note["type"] != "url_citation":
                        continue
                    if note["url"] not in sources:
                        sources.append(note["url"])
                    if citations is not None:
                        citation = {"url": note["url"], "title": note.get("title")}
                        start, end = note.get("start_index"), note.get("end_index")
                        if isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= len(part["text"]):
                            citation.update(start=offset + start, end=offset + end)
                        citations.append(citation)
    answer = "\n".join(parts)
    if not answer.strip():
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
        citations = []
        answer, sources = parse_response(json.load(response), citations)
    return {"question": question, "answer": answer, "sources": sources, "citations": citations}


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
        for url in sources:
            source_report.page_key(url)
        question = row["question"]
        named = [name for name in brands if classify(question, name, brands=brands)["label"] != "absent"]
        result = {"question": question, "answer": row["answer"], "sources": list(dict.fromkeys(sources)),
                  "named_brands": named, "brands": {
                      name: classify(row["answer"], name, brands=brands) for name in brands}}
        if "sample" in row:
            if type(row["sample"]) is not int or row["sample"] < 1:
                raise ValueError("Sample must be a positive integer")
            result["sample"] = row["sample"]
        if "citations" in row and isinstance(row["citations"], list):
            result["citations"] = row["citations"]
        results.append(result)
    return results


def validate_brands(brands):
    if not brands or any(not name.strip() for name in brands) or len(set(b.casefold() for b in brands)) != len(brands):
        raise ValueError("Supply distinct, nonempty brand names")


def report(results, origin, pending=0, summary=None):
    page = ['''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AgentClaw Open | Answer review</title>
<style>
body{background:#fafafa;color:#141414;font:16px/1.55 system-ui;margin:5% auto;padding:0 5%;max-width:940px}
h1{font-size:clamp(32px,6vw,54px);letter-spacing:-.05em;margin:.2em 0}
h2{font-size:20px}section,article{background:white;border:1px solid #ddd;border-radius:14px;padding:20px;margin:20px 0;overflow:auto}
table{width:100%;text-align:right;border-collapse:collapse}th,td{padding:10px;border-bottom:1px solid #eee}th:first-child{text-align:left}
a,strong{color:#111}article,th{overflow-wrap:anywhere}article:target{border-color:#111}details{margin:12px 0}p{white-space:pre-wrap;overflow-wrap:anywhere}summary{cursor:pointer}
</style><strong>AGENTCLAW OPEN</strong><h1>Answer review</h1>''',
            f'{escape(origin)} · {len(results)} answers · Rule-based estimates',
            f' · {pending} incomplete' if pending else '']
    for title, named in [("Discovery", False), ("Named in question", True)]:
        group = [row for row in results if bool(row.get("named_brands")) == named]
        if not group:
            continue
        page.append(f"<section><h2>{title} · {len(group)}</h2><table><tr><th>Brand</th>")
        page.extend(f"<th>{label.title()}</th>" for label in (*benchmark.LABELS, "review"))
        page.append("</tr>")
        for name in group[0]["brands"]:
            findings = [row["brands"][name] for row in group]
            labels = ["review" if f.get("review") else f["label"] for f in findings]
            page.append(f"<tr><th>{escape(name)}</th>")
            page.extend(f"<td>{labels.count(label)}</td>" for label in (*benchmark.LABELS, "review"))
            page.append("</tr>")
        page.append("</table></section>")
    if summary:
        page.append(source_report.render(summary))
    for number, row in enumerate(results, 1):
        page.append(f'<article id="answer-{number}"><h2>{number}. {escape(row["question"])}</h2>')
        if "sample" in row:
            page.append(f'Sample {row["sample"]}')
        if row.get("named_brands"):
            page.append("<p>Question names " + escape(", ".join(row["named_brands"])) + "</p>")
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
        if row["sources"]:
            page.append("<p>Provider citations</p>" if origin.startswith("OpenAI API · ") else "<p>Supplied sources</p>")
        for url in row["sources"]:
            page.append(f'<a href="{escape(url)}">{escape(url)}</a><br>')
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
    compare.add_argument("--html", action="store_true", help="Print a standalone HTML comparison")
    pages = commands.add_parser("pages", help="Compare two Search Console Pages CSV files")
    pages.add_argument("before", type=Path)
    pages.add_argument("after", type=Path)
    pages.add_argument("--scope", choices=("search", "generativeAi"), required=True)
    pages.add_argument("--before-dates", required=True, metavar="START:END")
    pages.add_argument("--after-dates", required=True, metavar="START:END")
    pages.add_argument("--run", type=Path, help="Optional results.json to match cited URLs")
    for name in ("import", "scan"):
        command = commands.add_parser(name)
        command.add_argument("--brand", required=True)
        command.add_argument("--domain", action="append", default=[], metavar="BRAND=HOST")
        command.add_argument("--competitor", action="append", default=[])
        if name == "import":
            command.add_argument("file", type=Path)
            command.add_argument("--provider")
            command.add_argument("--model")
        else:
            command.add_argument("--question", required=True)
            command.add_argument("--model", required=True)
    batch = commands.add_parser("batch", help="Preview or run a resumable question set")
    batch.add_argument("file", type=Path)
    batch.add_argument("--model", required=True)
    batch.add_argument("--brand", required=True)
    batch.add_argument("--competitor", action="append", default=[])
    batch.add_argument("--domain", action="append", default=[], metavar="BRAND=HOST")
    batch.add_argument("--repeat", type=int, default=1)
    batch.add_argument("--run", type=Path, help="New or existing run directory. Omit for preview.")
    batch.add_argument("--retry-failed", action="store_true")
    args = parser.parse_args()
    if args.command == "batch":
        from batches import execute
        brands = [b.strip() for b in [args.brand, *args.competitor]]
        validate_brands(brands)
        execute(args, brands, RULE_VERSION, ask, analyze, report)
        return
    if args.command == "pages":
        from pages import compare_pages
        print(json.dumps(compare_pages(args), indent=2, ensure_ascii=False))
        return
    if args.command == "compare":
        from comparison import compare_runs, render_comparison
        runs = [json.loads(path.read_text(encoding="utf-8")) for path in (args.before, args.after)]
        comparison = compare_runs(*runs)
        print(render_comparison(comparison) if args.html else json.dumps(comparison, indent=2, ensure_ascii=False))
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
        owners = {"marblerelay.example": "MarbleRelay", "canvasfin.example": "Canvasfin"}
        origin = "Fictional demo"
        rows = json.loads((ROOT / "examples/demo.json").read_text(encoding="utf-8"))
    else:
        brands = [b.strip() for b in [args.brand, *args.competitor]]
        owners = source_report.domain_map(args.domain, brands)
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
    summary = source_report.summarize(results, brands, owners)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder = Path("runs") / stamp
    folder.mkdir(parents=True)
    data = {"source_summary": summary, "origin": origin, "timestamp": stamp, "results": results,
            "provider": provider, "model": model, "rules": RULE_VERSION}
    (folder / "results.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    path = folder / "report.html"
    path.write_text(report(results, origin, summary=summary), encoding="utf-8")
    print(path.resolve())


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"Scan failed: {error}")
