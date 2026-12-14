"""Read benchmark inputs on stdin and emit a name-match baseline to stdout."""

import json
import re
import sys

for line in sys.stdin:
    if line.strip():
        row = json.loads(line)
        names = [row["brand"], *row["aliases"]]
        pattern = "|".join(re.escape(name) for name in names)
        mentioned = re.search(rf"(?<!\w)(?:{pattern})(?!\w)", row["answer"], re.IGNORECASE)
        print(json.dumps({"id": row["id"], "label": "mentioned" if mentioned else "absent"}))
