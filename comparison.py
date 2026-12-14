"""Compare saved estimates without calling a provider or re-scoring older answers."""
from benchmark import LABELS


def index_run(run):
    if not isinstance(run, dict) or not isinstance(run.get("results"), list) or not run["results"]:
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
        for name, finding in row["brands"].items():
            key = (row["question"].strip(), name.strip().casefold())
            if key in index:
                raise ValueError("Duplicate question and brand. Split repeated samples into separate runs.")
            if not name.strip() or not isinstance(finding, dict) or finding.get("label") not in LABELS:
                raise ValueError("Invalid brand or decision label")
            index[key] = (name, finding)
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
        name, previous = old.get(key, (None, None))
        other, current = new.get(key, (None, None))
        if previous is None:
            status = "missing_before"
        elif current is None:
            status = "missing_after"
        elif warnings or previous.get("review") or current.get("review"):
            status = "review"
        elif previous["label"] == current["label"]:
            status = "unchanged"
        else:
            status = "changed"
        pairs.append({"question": key[0], "brand": name or other, "status": status,
                      "before": previous, "after": current})
    return {"before": left, "after": right, "warnings": warnings, "pairs": pairs}
