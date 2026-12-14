"""Compare page-level Search Console exports locally, keeping missing pages explicit."""
import csv
import json
from collections import Counter
from datetime import date


def read_pages(path):
    pages = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        columns = {name.strip().lower(): name for name in reader.fieldnames or []}
        url_key = columns.get("top pages") or columns.get("page") or columns.get("url")
        if not url_key or not {"clicks", "impressions"} <= columns.keys():
            raise ValueError("Expected a Pages CSV with Top pages, Clicks and Impressions")
        for row in reader:
            url = (row[url_key] or "").strip()
            if not url or url in pages:
                raise ValueError(f"Missing or duplicate page at line {reader.line_num}")
            clicks = int(row[columns["clicks"]])
            impressions = int(row[columns["impressions"]])
            if min(clicks, impressions) < 0:
                raise ValueError("Counts cannot be negative")
            pages[url] = {"clicks": clicks, "impressions": impressions,
                          "ctr": clicks / impressions if impressions else None}
    if not pages:
        raise ValueError("Empty Pages CSV")
    return pages


def period(value):
    start, end = map(date.fromisoformat, value.split(":"))
    if start > end:
        raise ValueError("Dates must be ordered")
    return start, end


def compare_pages(args):
    start, end = period(args.before_dates)
    later, last = period(args.after_dates)
    if end >= later or end - start != last - later:
        raise ValueError("Use ordered, non-overlapping periods of equal length")
    before, after = read_pages(args.before), read_pages(args.after)
    sources = Counter()
    if args.run:
        run = json.loads(args.run.read_text(encoding="utf-8"))
        if not isinstance(run, dict) or not isinstance(run.get("results"), list):
            raise ValueError("Expected a results.json file")
        for row in run["results"]:
            if not isinstance(row, dict) or not isinstance(row.get("sources"), list):
                raise ValueError("Expected a list of sources per answer")
            sources.update(set(row["sources"]))
    pages = []
    for url in sorted(before.keys() | after.keys()):
        a, b = before.get(url), after.get(url)
        delta = None
        if a and b:
            delta = {key: b[key] - a[key] if a[key] is not None and b[key] is not None else None
                     for key in a}
        pages.append({"page": url, "before": a, "after": b, "delta": delta,
                      "answers_listing_url": sources[url] if args.run else None})
    return {"scope": args.scope, "before_dates": args.before_dates,
            "after_dates": args.after_dates, "pages": pages}
