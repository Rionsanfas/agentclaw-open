"""Sequential web-search scans with a single writer and durable per-sample checkpoints."""
import json
import os
from datetime import datetime, timezone
from urllib.error import HTTPError

from sources import domain_map, summarize


def save(path, content):
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    temp.replace(path)


def lock(stream):
    if os.name == "nt":
        import msvcrt
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)


def execute(args, brands, version, ask, analyze, report):
    owners = domain_map(getattr(args, "domain", []), brands)
    questions = json.loads(args.file.read_text(encoding="utf-8"))
    if not isinstance(questions, list) or not questions or any(
        not isinstance(q, str) or not q.strip() for q in questions
    ):
        raise ValueError("Supply a JSON array of nonempty question strings")
    questions = [q.strip() for q in questions]
    if len(set(questions)) != len(questions):
        raise ValueError("Use --repeat for duplicate questions")
    count = len(questions) * args.repeat
    if not args.model.strip() or not 1 <= count <= 100:
        raise ValueError("Supply a model and between 1 and 100 total requests")
    print(f"{len(questions)} questions × {args.repeat} samples = {count} planned requests")
    if args.run is None:
        print("Preview only. Add --run runs/NAME to execute or resume.")
        return

    folder = args.run
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ".batch.lock").open("a+b") as stream:
        lock(stream)
        config = {"questions": questions, "repeat": args.repeat, "model": args.model,
                  "brands": brands, "rules": version}
        checkpoint = folder / "batch.json"
        if checkpoint.exists():
            state = json.loads(checkpoint.read_text(encoding="utf-8"))
            if state["config"] != config:
                raise ValueError("Scan settings differ. Choose a new run directory.")
        else:
            if any(p.name != ".batch.lock" for p in folder.iterdir()):
                raise ValueError("Choose an empty folder or an existing batch")
            state = {"config": config, "timestamp": datetime.now(timezone.utc).isoformat(),
                     "tasks": [{"question": q, "sample": i, "status": "pending"}
                               for q in questions for i in range(1, args.repeat + 1)]}
        if not owners:
            owners = state.get("domain_map", {})
        state["domain_map"] = owners
        save(checkpoint, json.dumps(state, ensure_ascii=False))
        for task in state["tasks"]:
            if task["status"] == "done":
                continue
            if task["status"] != "pending" and not args.retry_failed:
                continue
            if not os.environ.get("OPENAI_API_KEY"):
                raise ValueError("Set OPENAI_API_KEY before running a live batch")
            task["status"] = "interrupted"
            task.pop("error", None)
            save(checkpoint, json.dumps(state, ensure_ascii=False))
            try:
                row = ask(task["question"], args.model)
                row["sample"] = task["sample"]
                task["result"] = analyze([row], brands)[0]
                task["status"] = "done"
            except (OSError, ValueError, KeyError, TypeError) as error:
                task["status"] = "failed"
                task["error"] = type(error).__name__
                if isinstance(error, HTTPError):
                    task["error"] = f"HTTP {error.code}"
            save(checkpoint, json.dumps(state, ensure_ascii=False))
            if task.get("error") in ("HTTP 400", "HTTP 401", "HTTP 403", "HTTP 404", "HTTP 429"):
                break

        rows = [t["result"] for t in state["tasks"] if t["status"] == "done"]
        incomplete = [t for t in state["tasks"] if t["status"] != "done"]
        origin = "OpenAI API · " + args.model
        summary = summarize(rows, brands, owners)
        data = {"source_summary": summary, "origin": origin, "provider": "OpenAI", "model": args.model, "rules": version,
                "results": rows, "timestamp": state["timestamp"], "incomplete": incomplete}
        save(folder / "results.json", json.dumps(data, indent=2, ensure_ascii=False))
        save(folder / "report.html", report(rows, origin, len(incomplete), summary=summary))
        print((folder / "report.html").resolve())
        if incomplete:
            raise ValueError(f"{len(incomplete)} incomplete samples. Inspect results.json before retrying.")
