"""Compare saved estimates without calling a provider or re-scoring older answers."""
from html import escape

from benchmark import LABELS


def index_run(run):
    if not isinstance(run, dict) or not isinstance(run.get("results"), list) or (not run["results"] and not run.get("incomplete")):
        raise ValueError("Expected a nonempty results.json file")
    origin = run.get("origin")
    if not isinstance(origin, str) or not origin.strip():
        raise ValueError("Missing run origin")
    live = origin.startswith("OpenAI API · ")
    metadata = {
        "origin": "OpenAI API" if live else origin,
        "provider": run.get("provider") or ("OpenAI" if live else None),
        "model": run.get("model") or (origin.split(" · ", 1)[1] if live else None),
        "rules": run.get("rules", "1"),
    }
    index = {}
    for row in run["results"]:
        if not isinstance(row, dict) or not isinstance(row.get("question"), str) or not row["question"].strip():
            raise ValueError("Missing buyer question")
        if not isinstance(row.get("brands"), dict) or not row["brands"]:
            raise ValueError("Missing tracked brands")
        sample = row.get("sample", 1)
        sources = row.get("sources", [])
        if type(sample) is not int or sample < 1 or not isinstance(sources, list) or any(
            not isinstance(url, str) for url in sources
        ):
            raise ValueError("Invalid sample or source list")
        for name, finding in row["brands"].items():
            key = (row["question"].strip(), name.strip().casefold(), sample)
            if key in index:
                raise ValueError("Duplicate question and brand. Supply unique sample numbers.")
            if not name.strip() or not isinstance(finding, dict) or finding.get("label") not in LABELS:
                raise ValueError("Invalid brand or decision label")
            index[key] = (name, finding, row)
    return metadata, index


def compare_runs(before, after):
    left, old = index_run(before)
    right, new = index_run(after)
    warnings = [field + " changed" for field in left if left[field] != right[field]]
    if "Imported answers" in (left["origin"], right["origin"]):
        for field in ("provider", "model"):
            if not left[field] or not right[field]:
                warnings.append(field + " unverified")
    pairs = []
    for key in sorted(old.keys() | new.keys()):
        name, previous, prior_row = old.get(key, (None, None, None))
        other, current, next_row = new.get(key, (None, None, None))
        changes = {}
        if previous and current:
            previous_urls = set(prior_row.get("sources", []))
            current_urls = set(next_row.get("sources", []))
            changes = {
                "question_group_changed": prior_row.get("named_brands") != next_row.get("named_brands"),
                "label_changed": previous["label"] != current["label"],
                "evidence_changed": any(previous.get(k) != current.get(k)
                                        for k in ("evidence", "conflicting_quotes")),
                "answer_changed": prior_row.get("answer") != next_row.get("answer"),
                "added_sources": sorted(current_urls - previous_urls),
                "removed_sources": sorted(previous_urls - current_urls),
                "citations_changed": prior_row.get("citations") != next_row.get("citations"),
            }
        if previous is None:
            status = "missing_before"
        elif current is None:
            status = "missing_after"
        elif (warnings or previous.get("review") or current.get("review")
              or prior_row.get("named_brands") != next_row.get("named_brands")):
            status = "review"
        elif not any(changes.values()):
            status = "unchanged"
        else:
            status = "changed"
        pairs.append({"question": key[0], "sample": key[2], "changes": changes, "brand": name or other, "status": status,
                      "before": previous, "after": current})
    return {"incomplete_before": before.get("incomplete", []),
            "incomplete_after": after.get("incomplete", []),
            "before": left, "after": right, "warnings": warnings, "pairs": pairs}

def render_comparison(data):
    page = ["""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AgentClaw Open | Comparison</title>
<style>
body{max-width:900px;margin:4em auto;padding:0 5%;font:16px/1.6 system-ui;color:#161616;overflow-wrap:anywhere}
article{border-top:1px solid #aaa;padding:1rem 0}h2{font-size:1.2rem}
section{display:grid;grid-template-columns:1fr 1fr;gap:1.5rem}
@media(max-width:600px){section{grid-template-columns:1fr;gap:0}}
</style><h1>Answer comparison</h1>"""]
    for side in ("before", "after"):
        info = data[side]
        settings = " · ".join(str(info[k]) for k in ("origin", "provider", "model") if info[k])
        count = len(data["incomplete_" + side])
        page.append(f"<p>{side.title()} · {escape(settings)} · {count} incomplete</p>")
    for side in ("before", "after"):
        for task in data["incomplete_" + side]:
            detail = f'{side.title()} · {task["question"]} · Sample {task["sample"]} · {task["status"]}'
            page.append("<p>" + escape(detail) + "</p>")
    for warning in data["warnings"]:
        page.append(f"<p>Review · {escape(warning)}</p>")
    for pair in data["pairs"]:
        page.append(f'<article><h2>{escape(pair["question"])}</h2>')
        page.append(f'<strong>{escape(pair["brand"])}</strong> · Sample {pair["sample"]} · {pair["status"]}')
        page.append("<section>")
        for side in ("before", "after"):
            finding = pair[side]
            page.append(f"<div><h3>{side.title()}</h3>")
            if finding:
                page.append(escape(finding["label"]))
                if finding.get("review"):
                    page.append(" · " + escape(str(finding["review"])))
                for quote in finding.get("conflicting_quotes") or [finding.get("evidence")]:
                    if quote:
                        page.append(f"<p>{escape(str(quote))}</p>")
            else:
                page.append("Missing")
            page.append("</div>")
        page.append("</section>")
        for key, value in pair["changes"].items():
            if value:
                page.append("<p>" + key.replace("_", " ").capitalize())
                if isinstance(value, list):
                    page.append("<br>" + "<br>".join(escape(url) for url in value))
                page.append("</p>")
        page.append("</article>")
    return "".join(page) + "</html>"
