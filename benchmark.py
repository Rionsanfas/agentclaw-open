"""Score buyer-recommendation labels against AgentClaw's public benchmark."""

import argparse
import json
from collections import Counter
from pathlib import Path

LABELS = ("absent", "mentioned", "shortlisted", "recommended", "discouraged")
DATASET = Path(__file__).resolve().parent / "data" / "v0.2.0.jsonl"
INPUT_FIELDS = ("id", "question", "answer", "brand", "aliases")


def read_records(path):
    records = {}
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            location = f"{path}:{line_number}"
            try:
                row = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"{location}: {error.msg}") from error
            if not isinstance(row, dict):
                raise ValueError(f"{location}: expected a JSON object")
            case_id = row.get("id")
            if not isinstance(case_id, str) or not case_id or case_id.strip() != case_id:
                raise ValueError(f"{location}: expected a nonempty string ID without outer spaces")
            if case_id in records:
                raise ValueError(f"{location}: duplicate ID {case_id}")
            if row.get("label") not in LABELS:
                raise ValueError(f"{location}: expected one of {', '.join(LABELS)}")
            records[case_id] = row
    if not records:
        raise ValueError(f"{path}: expected at least one record")
    return records


def load_dataset(path):
    records = read_records(path)
    for case_id, row in records.items():
        for field in ("question", "answer", "brand", "rationale"):
            value = row.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{case_id}: {field} must be a nonempty string")
        aliases = row.get("aliases")
        if not isinstance(aliases, list) or any(
            not isinstance(alias, str) or not alias.strip() for alias in aliases
        ):
            raise ValueError(f"{case_id}: aliases must be an array of nonempty strings")
        names = [row["brand"], *aliases]
        if len({name.strip().casefold() for name in names}) != len(names):
            raise ValueError(f"{case_id}: duplicate brand name or alias")
        if "evidence" not in row:
            raise ValueError(f"{case_id}: evidence is required")
        evidence = row["evidence"]
        if row["label"] == "absent":
            if evidence is not None:
                raise ValueError(f"{case_id}: absent cases require null evidence")
        elif not isinstance(evidence, str) or not evidence.strip() or evidence not in row["answer"]:
            raise ValueError(f"{case_id}: evidence must quote an exact passage from the answer")
    return records


def score(gold, predictions):
    missing = sorted(gold.keys() - predictions.keys())
    unknown = sorted(predictions.keys() - gold.keys())
    if missing or unknown:
        problems = []
        if missing:
            problems.append(f"missing IDs: {', '.join(missing)}")
        if unknown:
            problems.append(f"unknown IDs: {', '.join(unknown)}")
        raise ValueError("predictions must match the dataset: " + ". ".join(problems))

    confusion = {label: dict.fromkeys(LABELS, 0) for label in LABELS}
    errors = []
    for case_id, row in gold.items():
        expected = row["label"]
        predicted = predictions[case_id]["label"]
        confusion[expected][predicted] += 1
        if expected != predicted:
            errors.append({
                "id": case_id,
                "expected": expected,
                "predicted": predicted,
                "evidence": row["evidence"],
                "rationale": row["rationale"],
            })

    per_label = {}
    for label in LABELS:
        correct = confusion[label][label]
        support = sum(confusion[label].values())
        predicted_count = sum(row[label] for row in confusion.values())
        per_label[label] = {
            "support": support,
            "predicted": predicted_count,
            "precision": correct / predicted_count if predicted_count else 0.0,
            "recall": correct / support if support else 0.0,
            "f1": 2 * correct / (support + predicted_count) if support + predicted_count else 0.0,
        }
    represented_f1 = [metrics["f1"] for metrics in per_label.values() if metrics["support"]]
    return {
        "cases": len(gold),
        "correct": len(gold) - len(errors),
        "accuracy": (len(gold) - len(errors)) / len(gold),
        "macro_f1": sum(represented_f1) / len(represented_f1),
        "per_label": per_label,
        "confusion": confusion,
        "errors": errors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate", help="Check the benchmark records")
    commands.add_parser("export", help="Write unlabeled inputs as JSONL to stdout")
    scoring = commands.add_parser("score", help="Score JSONL predictions")
    scoring.add_argument("predictions", type=Path)
    scoring.add_argument("--json", action="store_true", help="Print the full machine-readable report")
    args = parser.parse_args()

    try:
        gold = load_dataset(args.dataset)
        if args.command == "validate":
            counts = Counter(row["label"] for row in gold.values())
            print(f"Validated {len(gold)} cases")
            for label in LABELS:
                print(f"  {label:<12} {counts[label]}")
        elif args.command == "export":
            for row in gold.values():
                print(json.dumps({field: row[field] for field in INPUT_FIELDS}, ensure_ascii=False))
        else:
            report = score(gold, read_records(args.predictions))
            if args.json:
                print(json.dumps(report, indent=2, ensure_ascii=False))
            else:
                print(f"Accuracy    {report['correct']}/{report['cases']} ({report['accuracy']:.1%})")
                print(f"Macro F1    {report['macro_f1']:.3f}")
                print(f"{'Label':<12} {'Support':>7} {'Precision':>9} {'Recall':>7} {'F1':>7}")
                for label, metrics in report["per_label"].items():
                    print(
                        f"{label:<12} {metrics['support']:>7} {metrics['precision']:>9.3f}"
                        f" {metrics['recall']:>7.3f} {metrics['f1']:>7.3f}"
                    )
    except (OSError, ValueError) as error:
        parser.exit(2, f"Error: {error}\n")


if __name__ == "__main__":
    main()
