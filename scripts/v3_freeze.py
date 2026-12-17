"""Offline only. Validate the reviewed appendix against the exact signed sources."""

import re
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from backend.common import DATA, ROOT, read, save, sha
from backend.v3 import corpus


def freeze(path):
    book, _, snap = corpus.load_lab()
    active = read(corpus.PIN.with_name("experiment.json"))
    if active["snapshot"] != snap:
        raise ValueError("Wrong edition")
    labels = []
    for line in path.read_text().splitlines():
        if not re.match(r"\| Q\d", line):
            continue
        label, question, fmt, n, clause, value, test = map(
            str.strip, line.strip().strip("|").split("|")
        )
        pages = [int(s) for s in re.findall(r"F(\d+)", test)]
        refs = [
            r["id"]
            for r in book["rows"][: book["count"]]
            if r["format"] == fmt and r["clause"] == clause and r["page"] == int(n)
        ]
        if not value or not refs:
            raise ValueError("Missing reference for " + label)
        for page in pages:
            row = book["rows"][book["count"] + page - 1]
            if (row["page"], row["clause"], row["format"]) != (page, clause, fmt):
                raise ValueError("Experimental page mismatch")
        labels.append(
            dict(
                id=uuid5(NAMESPACE_URL, "verity-v3-dev-" + question).hex[:16],
                label=label,
                question=question,
                format=fmt,
                page=int(n),
                clause=clause,
                expected=value,
                group="target" if pages else "control",
                pages=pages,
                refs=refs,
                alternatives=[],
            )
        )
    queue = [{k: r[k] for k in ("id", "question")} for r in labels]
    if (
        len(queue) != 30
        or sha(queue) != active["queue"]
        or sorted(i for r in labels for i in r["pages"]) != list(range(1, 21))
    ):
        raise ValueError("Different queue or fixture")
    for dest, payload in [
        (ROOT / "private/v3/evaluator.json", labels),
        (DATA / "v3/questions.json", queue),
    ]:
        if dest.exists():
            if read(dest) != payload:
                raise ValueError(
                    "Existing private data differs. Refusing to overwrite."
                )
        elif "--reviewed" in sys.argv:
            save(dest, payload)
        else:
            raise ValueError(
                "Review all source clauses and use --reviewed to create a missing copy"
            )
    print(
        "Verified 30 questions, three reference mappings and 20 experimental pages. Queue",
        sha(queue),
    )


if __name__ == "__main__":
    freeze(Path(sys.argv[1]))
