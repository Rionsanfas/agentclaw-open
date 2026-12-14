"""Summarize observed URLs and answer outcomes without contacting any sites."""
import re
from html import escape
from urllib.parse import urlsplit


def domain_map(entries, brands):
    owners = {}
    for entry in entries:
        brand, separator, host = entry.partition("=")
        host = host.strip().lower().rstrip(".").encode("idna").decode()
        brand = brand.strip()
        if not separator or brand not in brands or "." not in host or any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
            for part in host.split(".")
        ):
            raise ValueError("Use --domain 'Tracked Brand=example.com' with a bare hostname")
        if host in owners and owners[host] != brand:
            raise ValueError(f"Conflicting owners for {host}")
        owners[host] = brand
    return owners


def owner_for(host, owners):
    parts = host.split(".")
    for offset in range(len(parts)):
        suffix = ".".join(parts[offset:])
        if suffix in owners:
            return owners[suffix]
    return None


def page_key(url):
    parsed = urlsplit(url)
    if (not parsed.hostname or not parsed.hostname.strip(".") or
            any(c.isspace() or c in "%\\" for c in parsed.netloc) or
            parsed.username is not None):
        raise ValueError("Source URLs must use an unambiguous host without credentials")
    _ = parsed.port  # Reject invalid ports before saving a batch sample.
    host = parsed.hostname.lower().rstrip(".").encode("idna").decode()
    # Preserve query strings, ports and hash routes. Fold ordinary section anchors.
    fragment = parsed.fragment if parsed.fragment.startswith(("/", "!")) else ""
    address = parsed._replace(netloc=parsed.netloc.lower(), path=parsed.path or "/",
                              fragment=fragment).geturl()
    return host, address


def rank(index, owners, target):
    rows = []
    for key, item in index.items():
        owner = owner_for(item["host"], owners)
        role = "unclassified"
        if owner:
            role = "owned" if owner == target else "competitor"
        rows.append({"key": key, "brand": owner, "role": role,
                     "count": len(item["answers"]), "answers": item["answers"]})
    return sorted(rows, key=lambda row: (-row["count"], row["key"]))


def summarize(results, brands, owners):
    target = brands[0]
    pages, domains, gaps = {}, {}, []
    for number, row in enumerate(results, 1):
        owned_urls = []
        for url in row["sources"]:
            host, address = page_key(url)
            if owner_for(host, owners) == target:
                owned_urls.append(url)
            for index, key in ((pages, address), (domains, host)):
                item = index.setdefault(key, {"host": host, "answers": []})
                if not item["answers"] or item["answers"][-1] != number:
                    item["answers"].append(number)

        decision = row["brands"][target]
        if decision.get("review") or decision["label"] == "recommended":
            continue
        alternatives = [name for name in brands[1:] if
                        row["brands"][name]["label"] == "recommended"
                        and not row["brands"][name].get("review")]
        if alternatives:
            gaps.append({"answer": number, "target_label": decision["label"],
                         "recommended": alternatives, "owned_urls": owned_urls,
                         "named_question": bool(row.get("named_brands"))})
    return {"target": target, "domain_map": owners, "domains": rank(domains, owners, target),
            "pages": rank(pages, owners, target), "competitor_picks": gaps}


def render(summary):
    target = escape(summary["target"])
    parts = []
    if summary["competitor_picks"]:
        parts.append(f"<section><h2>Competitor picks · {target} was not recommended</h2>")
        for gap in summary["competitor_picks"]:
            number = gap["answer"]
            names = escape(", ".join(gap["recommended"]))
            group = "Named in question" if gap["named_question"] else "Discovery"
            parts.append(f'<p><a href="#answer-{number}">Answer {number}</a> · {group}<br>'
                         f'<strong>{names}</strong> recommended · {target} {gap["target_label"]}')
            if gap["owned_urls"]:
                parts.append(f"<br>The answer also lists a page from {target}.")
            parts.append("</p>")
        parts.append("</section>")
    if summary["domains"]:
        parts.append("<section><h2>Source coverage</h2>"
                     "<p>Each page or host counts once per answer. Select an answer to inspect its evidence.</p>")
        for field, title in (("domains", "Host"), ("pages", "Page")):
            parts.append(f"<details open><summary>{title} coverage</summary>"
                         f"<table><tr><th>{title}</th><th>Owner</th><th>Count</th><th>Answers</th></tr>")
            for row in summary[field]:
                links = ", ".join(f'<a href="#answer-{i}">{i}</a>' for i in row["answers"])
                owner = escape(row["brand"] or "Unclassified")
                parts.append(f'<tr><th>{escape(row["key"])}</th><td>{owner}</td>'
                             f'<td>{row["count"]}</td><td>{links}</td></tr>')
            parts.append("</table></details>")
        parts.append("</section>")
    return "".join(parts)
